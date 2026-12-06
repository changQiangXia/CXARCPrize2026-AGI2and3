import os
import bz2
import pickle
import numpy as np

def hashable(guess):
    return tuple(map(tuple, guess))

def score_sum(guesses, getter):
    guess_list = list(guesses.values())
    scores = {}
    for g in guess_list:
        h = hashable(g["solution"])
        x = scores[h] = scores.get(h, [[], g["solution"]])
        x[0].append(g)
    scores = [(getter(sc), o) for sc, o in scores.values()]
    scores = sorted(scores, key=(lambda x: x[0]), reverse=True)
    ordered_outputs = [x[-1] for x in scores]
    return ordered_outputs

def getter_full_probmul_3(guesses, baseline=3):
    inf_score = np.sum([baseline-g["beam_score"] for g in guesses])
    aug_score = np.mean([np.sum([baseline-s for s in g["score_aug"]]) for g in guesses])
    return inf_score + aug_score

def score_full_probmul_3(guesses):
    return score_sum(guesses, getter_full_probmul_3)

def getter_kgmon(guesses):
    inf_score = len(guesses)
    aug_score = np.mean([np.mean(g["score_aug"]) for g in guesses])
    return inf_score - aug_score

def score_kgmon(guesses):
    return score_sum(guesses, getter_kgmon)


def ranked_kgmon(guesses):
    """Return unique candidates with their kgmon score, best first."""
    grouped = {}
    for guess in guesses.values():
        key = hashable(guess["solution"])
        grouped.setdefault(
            key, {"solution": guess["solution"], "guesses": []}
        )["guesses"].append(guess)
    ranked = [
        (getter_kgmon(group["guesses"]), group["solution"])
        for group in grouped.values()
    ]
    ranked.sort(
        key=lambda item: (
            -float(item[0]),
            tuple(map(tuple, item[1])),
        )
    )
    return ranked


def _append_unique_grid(chosen, solution, limit):
    if any(np.array_equal(existing, solution) for existing in chosen):
        return chosen
    if len(chosen) < limit:
        return chosen + [solution]
    return chosen


selection_algorithms = [
    score_full_probmul_3,
    score_kgmon,
]


class ArcDecoder:
    
    def __init__(self, dataset, n_guesses):
        self.dataset = dataset
        self.n_guesses = n_guesses
        self.decoded_results = {}

    def load_decoded_results(self, store, run_name=""):
        for key in os.listdir(store):
            try:
                with bz2.BZ2File(os.path.join(store, key)) as f:
                    outputs = pickle.load(f)
            except Exception as e:  # a worker killed mid-write leaves a truncated file
                print(f"*** skipping unreadable result file {key}: {e!r}")
                continue
            base_key = key.split(".")[0]
            self.decoded_results[base_key] = self.decoded_results.get(base_key, {})
            for i, sample in enumerate(outputs):
                self.decoded_results[base_key][f"{key}{run_name}.out{i}"] = sample

    def run_selection_algo(self, selection_algorithm=score_kgmon):
        return {bk: selection_algorithm({k: g for k, g in v.items()}) for bk, v in self.decoded_results.items()}

    @staticmethod
    def split_passes(decoded_results):
        """Split decoded candidates into primary and independent second runs.

        The adaptive candidate writes primary candidates without a pass suffix
        and tail reruns with ``.p2`` in the source filename.
        """
        primary = {}
        secondary = {}
        for output_key, samples in decoded_results.items():
            primary_samples = {
                sample_id: sample
                for sample_id, sample in samples.items()
                if ".p2" not in sample_id.split(".out", 1)[0]
            }
            secondary_samples = {
                sample_id: sample
                for sample_id, sample in samples.items()
                if ".p2" in sample_id.split(".out", 1)[0]
            }
            if primary_samples:
                primary[output_key] = primary_samples
            if secondary_samples:
                secondary[output_key] = secondary_samples
        return primary, secondary

    def run_gated_selection_algo(self, quantile=0.5):
        """Select one calibrated top-2 set per low-confidence output.

        Candidate scores are comparable within a TTT pass but not necessarily
        across passes. Mixing passes can amplify support for a reproducible
        wrong grid, so low-confidence outputs switch to the independent pass
        only when that pass has a stronger top-1 candidate.
        """
        primary, secondary = self.split_passes(self.decoded_results)
        primary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in primary.items()
        }
        secondary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in secondary.items()
        }
        confidences = [
            ranked[0][0]
            for ranked in primary_ranked.values()
            if ranked
        ]
        threshold = (
            float(np.quantile(confidences, quantile))
            if confidences
            else float("-inf")
        )

        selected = {}
        for output_key in sorted(set(primary) | set(secondary)):
            base = primary_ranked.get(output_key, [])
            alternate = secondary_ranked.get(output_key, [])
            use_alternate = (
                alternate
                and (
                    not base
                    or (
                        base[0][0] <= threshold
                        and alternate[0][0] > base[0][0]
                    )
                )
            )
            chosen_ranked = alternate if use_alternate else base
            fallback_ranked = base if use_alternate else alternate
            chosen = [
                solution
                for _, solution in chosen_ranked[: self.n_guesses]
            ]
            if len(chosen) < self.n_guesses:
                for _, solution in fallback_ranked:
                    chosen = _append_unique_grid(
                        chosen, solution, self.n_guesses
                    )
                    if len(chosen) == self.n_guesses:
                        break
            selected[output_key] = chosen
        return selected

    def run_rank_fusion_selection_algo(self, quantile=0.4):
        """Rerank only the least-confident outputs with cross-pass rank votes.

        Raw kgmon values are calibrated within one TTT pass, not across passes.
        This policy therefore uses only each pass's candidate rank: a candidate
        gets one vote when it is that pass's top answer, with a small reciprocal
        rank term to break ties. Confident primary outputs never enter fusion.
        """
        primary, secondary = self.split_passes(self.decoded_results)
        primary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in primary.items()
        }
        secondary_ranked = {
            output_key: ranked_kgmon(samples)
            for output_key, samples in secondary.items()
        }
        confidences = [
            ranked[0][0]
            for ranked in primary_ranked.values()
            if ranked
        ]
        threshold = (
            float(np.quantile(confidences, quantile))
            if confidences
            else float("-inf")
        )

        selected = {}
        for output_key in sorted(set(primary) | set(secondary)):
            base = primary_ranked.get(output_key, [])
            alternate = secondary_ranked.get(output_key, [])
            if base and base[0][0] > threshold:
                selected[output_key] = [
                    solution for _, solution in base[: self.n_guesses]
                ]
                continue

            fused = {}
            for ranked in (base, alternate):
                for rank, (_, solution) in enumerate(ranked[:6], start=1):
                    key = hashable(solution)
                    entry = fused.setdefault(
                        key,
                        {
                            "solution": solution,
                            "top_votes": 0,
                            "best_reciprocal_rank": 0.0,
                        },
                    )
                    entry["top_votes"] += int(rank == 1)
                    entry["best_reciprocal_rank"] = max(
                        entry["best_reciprocal_rank"], 1.0 / rank
                    )
            ordered = sorted(
                fused.values(),
                key=lambda entry: (
                    -entry["top_votes"],
                    -entry["best_reciprocal_rank"],
                    hashable(entry["solution"]),
                ),
            )
            chosen = [
                entry["solution"] for entry in ordered[: self.n_guesses]
            ]
            if len(chosen) < self.n_guesses:
                for ranked in (base, alternate):
                    for _, solution in ranked:
                        chosen = _append_unique_grid(
                            chosen, solution, self.n_guesses
                        )
                        if len(chosen) == self.n_guesses:
                            break
                    if len(chosen) == self.n_guesses:
                        break
            selected[output_key] = chosen
        return selected

    def benchmark_selection_algos(self):
        print("*** Benchmark selection algorithms...")

        labels = {}
        num_tasks_per_puzzle = {}
        num_solved_keys = 0
        num_total_keys = 0

        correct_beam_scores = []

        for basekey, basevalues in self.decoded_results.items():

            mult_key, mult_sub = basekey.split("_")
            num_tasks_per_puzzle[mult_key] = max(num_tasks_per_puzzle.get(mult_key, 0), int(mult_sub) + 1)

            labels[basekey] = correct_solution = self.dataset.replies[basekey][0]

            for subkey, sample in basevalues.items():

                solution = sample["solution"]
                beam_score = sample["beam_score"]
                aug_mean = np.mean(sample["score_aug"])

                if np.shape(correct_solution) != np.shape(solution):
                    corr_str = "bad_xy_size"
                elif np.array_equal(correct_solution, solution):
                    corr_str = "ALL_CORRECT"
                    num_solved_keys += 1
                    correct_beam_scores.append(beam_score)
                else:
                    corr_str = "bad_content"

                output_len = f"{solution.shape[0]}x{solution.shape[1]}"

                if corr_str == "ALL_CORRECT":
                    print(f"{corr_str}:{beam_score:8.5f} - {aug_mean:8.5f} {output_len:5s} [{subkey}]")
                num_total_keys += 1

        print(f" subkeys: {num_solved_keys}/{num_total_keys}")
        print(f" avg correct beam score: {np.mean(correct_beam_scores):8.5f}")
        print(f" max correct beam score: {np.max(correct_beam_scores):8.5f}")

        num_puzzles = len(num_tasks_per_puzzle)

        for selection_algorithm in selection_algorithms:
            name = selection_algorithm.__name__
            selected = self.run_selection_algo(selection_algorithm)
            correct_puzzles = {k for k, v in selected.items() if any(np.array_equal(guess, labels[k]) for guess in v[:self.n_guesses])}
            print(correct_puzzles)
            score = sum(1/num_tasks_per_puzzle[k.split("_")[0]] for k in correct_puzzles)
            print(f" acc: {score:5.1f}/{num_puzzles:3} ('{name}')")
