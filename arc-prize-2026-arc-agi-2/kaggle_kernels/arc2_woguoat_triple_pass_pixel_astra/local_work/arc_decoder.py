import os
import bz2
import pickle
from collections import Counter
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


def pixel_supermajority(candidates, attempt2, required_votes=3):
    incumbent = np.asarray(attempt2)
    grids = [
        np.asarray(candidate)
        for candidate in candidates
        if np.asarray(candidate).shape == incumbent.shape
    ]
    if len(grids) < required_votes:
        return incumbent.copy()
    result = incumbent.copy()
    for row in range(result.shape[0]):
        for column in range(result.shape[1]):
            counts = Counter(
                int(grid[row, column]) for grid in grids
            )
            current = int(incumbent[row, column])
            maximum = max(counts.values())
            alternatives = [
                color
                for color, count in counts.items()
                if color != current and count == maximum
            ]
            if alternatives and maximum >= required_votes:
                result[row, column] = min(alternatives)
    return result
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

    def run_pixel_supermajority_overlay(self):
        """Keep global KGMon attempt 1 and guard attempt 2 by A/B votes."""
        primary, secondary = self.split_passes(self.decoded_results)
        primary_ranked = {
            key: ranked_kgmon(samples)
            for key, samples in primary.items()
        }
        secondary_ranked = {
            key: ranked_kgmon(samples)
            for key, samples in secondary.items()
        }
        selected = self.run_selection_algo()
        result = {}
        for output_key, guesses in selected.items():
            attempt1 = np.asarray(guesses[0])
            attempt2 = (
                np.asarray(guesses[1])
                if len(guesses) > 1
                else attempt1.copy()
            )
            candidates = [
                solution
                for _, solution in (
                    primary_ranked.get(output_key, [])[:2]
                    + secondary_ranked.get(output_key, [])[:2]
                )
            ]
            strong_candidates = [
                solution
                for _, solution in (
                    primary_ranked.get(output_key, [])[:6]
                    + secondary_ranked.get(output_key, [])[:6]
                )
            ]
            guarded = pixel_supermajority(candidates, attempt2, 3)
            high_quorum = pixel_supermajority(
                strong_candidates, attempt2, 10
            )
            replacement = (
                high_quorum
                if not np.array_equal(high_quorum, attempt2)
                else guarded
            )
            primary_items = primary_ranked.get(output_key, [])
            secondary_items = secondary_ranked.get(output_key, [])
            if (
                (
                    np.array_equal(replacement, attempt1)
                    or np.array_equal(replacement, attempt2)
                )
                and len(primary_items) > 1
                and secondary_items
                and np.array_equal(
                    np.asarray(primary_items[0][1]),
                    np.asarray(secondary_items[0][1]),
                )
            ):
                replacement = np.asarray(primary_items[1][1])
            if (
                np.array_equal(replacement, attempt1)
                or np.array_equal(replacement, attempt2)
            ):
                result[output_key] = [attempt1, attempt2]
            else:
                result[output_key] = [attempt1, replacement]
        return result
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
