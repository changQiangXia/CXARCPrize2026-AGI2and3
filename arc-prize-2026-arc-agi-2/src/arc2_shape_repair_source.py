"""Source transform for a targeted ARC2 shape-constrained repair pass."""

from __future__ import annotations


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count}")
    return source.replace(old, new, 1)


def patch_solver_source(source: str) -> str:
    source = _replace_once(
        source,
        "from arc_loader import ArcDataset, QwenFormatter\n",
        (
            "from arc_loader import ArcDataset, QwenFormatter\n"
            "from arc2_shape_constraint import (\n"
            "    allowed_shape_token_ids,\n"
            "    constrained_output_length,\n"
            "    strict_identity_shape,\n"
            ")\n"
        ),
        "shape helper import",
    )
    source = _replace_once(
        source,
        "def turbo_dfs(model, logits, max_new_tokens, max_score, scores, pos, cache, start_time, end_time) -> dict:\n",
        (
            "def turbo_dfs(model, logits, max_new_tokens, max_score, scores, "
            "pos, cache, start_time, end_time, allowed_by_index=None, "
            "output_index=0) -> dict:\n"
        ),
        "turbo_dfs signature",
    )
    source = _replace_once(
        source,
        "        for t in ARC_TOKENS:\n"
        "            score = nll[i, t].item()\n",
        (
            "        allowed = (\n"
            "            allowed_by_index(output_index)\n"
            "            if allowed_by_index is not None\n"
            "            else ARC_TOKENS\n"
            "        )\n"
            "        for t in ARC_TOKENS:\n"
            "            if t not in allowed:\n"
            "                continue\n"
            "            score = nll[i, t].item()\n"
        ),
        "turbo_dfs token filter",
    )
    source = _replace_once(
        source,
        "            if score < max_score:\n",
        (
            "            forced = (\n"
            "                allowed_by_index is not None\n"
            "                and len(allowed) == 1\n"
            "                and t in allowed\n"
            "            )\n"
            "            if forced or score < max_score:\n"
        ),
        "mandatory structural token",
    )
    source = _replace_once(
        source,
        "            cache=outputs.past_key_values,\n"
        "            start_time=start_time,\n"
        "            end_time=end_time,\n"
        "        )\n",
        (
            "            cache=outputs.past_key_values,\n"
            "            start_time=start_time,\n"
            "            end_time=end_time,\n"
            "            allowed_by_index=allowed_by_index,\n"
            "            output_index=output_index + 1,\n"
            "        )\n"
        ),
        "turbo_dfs recursive filter",
    )
    source = _replace_once(
        source,
        "def inference_turbo_dfs(model, prefix_tokens, max_new_tokens, max_score, end_time):\n",
        (
            "def inference_turbo_dfs(model, prefix_tokens, max_new_tokens, "
            "max_score, end_time, allowed_by_index=None):\n"
        ),
        "inference signature",
    )
    source = _replace_once(
        source,
        "        cache=outputs.past_key_values,\n"
        "        start_time=time.time(),\n"
        "        end_time=end_time,\n"
        "    )\n",
        (
            "        cache=outputs.past_key_values,\n"
            "        start_time=time.time(),\n"
            "        end_time=end_time,\n"
            "        allowed_by_index=allowed_by_index,\n"
            "        output_index=0,\n"
            "    )\n"
        ),
        "inference shape filter",
    )
    marker = (
        "        memory_allocated = torch.cuda.max_memory_allocated() // 1024**2\n"
        '        print(f"[Rank {rank}] allocated {memory_allocated}MB for inference")\n'
    )
    repair = r'''
        if os.getenv("ARC_SHAPE_REPAIR", "0") == "1" and time.time() < end_time:
            task_query = arc_test_set.queries[key]
            for test_id, subkeys in test_id_to_subkeys.items():
                if time.time() >= end_time:
                    break
                expected_shape = strict_identity_shape(
                    task_query["train"],
                    task_query["test"][int(test_id)]["input"],
                )
                if expected_shape is None:
                    continue
                existing = []
                for filename in os.listdir(dir_outputs):
                    if not filename.startswith(f"{key}_{test_id}."):
                        continue
                    try:
                        with bz2.BZ2File(os.path.join(dir_outputs, filename)) as handle:
                            existing.extend(pickle.load(handle))
                    except Exception:
                        continue
                if any(
                    np.shape(sample["solution"]) == expected_shape
                    for sample in existing
                ):
                    print(
                        f"[Rank {rank}] shape repair skipped {key}_{test_id}: "
                        "target shape already covered",
                        flush=True,
                    )
                    continue
                repair_subkeys = [
                    subkeys[offset]
                    for offset in (0, 4, 8, 12)
                    if offset < len(subkeys)
                ]
                print(
                    f"[Rank {rank}] shape repair {key}_{test_id} "
                    f"target={expected_shape} views={len(repair_subkeys)}",
                    flush=True,
                )
                for subkey in repair_subkeys:
                    if time.time() >= end_time:
                        break
                    sample = eval_ds.get(subkey, formatter)
                    transformed_shape = tuple(
                        map(
                            int,
                            np.shape(
                                eval_ds.queries[subkey]["test"][0]["input"]
                            ),
                        )
                    )
                    repair_max_tokens = constrained_output_length(
                        transformed_shape
                    )
                    dfs_result = inference_turbo_dfs(
                        model,
                        [tokenizer.encode(sample["input"])],
                        repair_max_tokens,
                        max_score,
                        end_time,
                        allowed_by_index=lambda output_index, shape=transformed_shape: (
                            allowed_shape_token_ids(shape, output_index)
                        ),
                    )
                    repaired = []
                    for _, scored_beams in dfs_result:
                        for beam_score, tokens in scored_beams:
                            array = formatter.convert_tokens_to_array(tokens)
                            if array is None or tuple(array.shape) != transformed_shape:
                                continue
                            solution = puzzle_ds_multi.invert_mod(
                                array,
                                subkey,
                                inv_perm=True,
                            )
                            if tuple(np.shape(solution)) != expected_shape:
                                continue
                            grid_id = (key + "_" + test_id, tuple(map(tuple, solution)))
                            if grid_id in known_scores:
                                augmented_scores = known_scores[grid_id]
                            else:
                                aug_dataset = ArcDataset(
                                    keys=[key + "_" + test_id],
                                    queries={
                                        key + "_" + test_id: puzzle_ds_multi.queries.get(
                                            key + "_" + test_id
                                        )
                                    },
                                    replies={
                                        key + "_" + test_id: [solution.tolist()]
                                    },
                                )
                                aug_dataset = aug_dataset.augment(
                                    seed=hash(key + "_" + test_id) % 1024**2
                                )
                                aug_dataset = aug_dataset.cut_to_len(
                                    formatter=formatter,
                                    name="input",
                                    max_len=max_seq_length - repair_max_tokens,
                                )
                                aug_queries = []
                                aug_answers = []
                                for augmented_sample in aug_dataset.as_list(formatter):
                                    aug_queries.append(augmented_sample["input"])
                                    aug_answers.append(augmented_sample["reply"])
                                augmented_scores = (
                                    calc_scores(
                                        aug_queries[:4],
                                        aug_answers[:4],
                                        tokenizer,
                                        model,
                                    )
                                    + calc_scores(
                                        aug_queries[4:],
                                        aug_answers[4:],
                                        tokenizer,
                                        model,
                                    )
                                )
                                known_scores[grid_id] = augmented_scores
                            repaired.append(
                                {
                                    "beam_score": beam_score,
                                    "score_aug": augmented_scores,
                                    "solution": solution,
                                }
                            )
                    if repaired:
                        with bz2.BZ2File(
                            os.path.join(dir_outputs, subkey + ".shape"),
                            "w",
                        ) as handle:
                            pickle.dump(repaired, handle)

'''
    return _replace_once(source, marker, repair + marker, "shape repair pass")
