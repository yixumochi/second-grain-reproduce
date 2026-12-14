# Engineering validation

[Project overview](../README.md) · [Reproduction guide](reproduction.md) · [Recorded checks and samples](verification-results.json) · [Verification script](../scripts/verify_replay.py)

A cut that used to fit can become invalid when a stock record changes. This review asks three questions. Which assignment must change? Can every displayed part be traced to its source? Which conclusions still require new evidence?

## What changes when stock changes?

In the saved backing correction, the allocator adds 15 members from 10 stock sources to address a missing support for cladding. The [decision](../baseline/results/baseline/decision.json) selects horizontal rails with jamb returns. Two other options encountered unsupported execution paths. The choice is specific to this implementation and the frozen inputs.

The [controlled experiment](../baseline/src/timber_baseline/change_experiment.py) varies the input to that correction. All three observations are synthetic.

| Input | Decision | Effect |
| --- | --- | --- |
| Only the coordinate frame changes under a known transform | `UNCHANGED` | Preserve the allocation. |
| A confirmed length places the original rail beyond the new end | `REALLOCATED` | Move one member and preserve the other 14 assignments. |
| One endpoint is unobserved | `NEEDS_EVIDENCE` | Defer the inventory update. |

The rail originally occupied **3,168.278–4,068.278 mm** on stock `119600_001`. The usable end moved from 4,267.2 to 4,058.278 mm. The problem is the final **10 mm** of the planned interval. Total board length alone cannot tell us whether another interval is free.

The replay assigns the 900 mm rail to the first 900 mm of offcut `119270_009`. It preserves existing physical cuts and locked assignments. It also rebuilds the analysis inputs, withholds old solver values and records `REQUIRES_NEW_SOLVE`.

## Trace a part to stock

The public [Timber Shelter](https://yixumochi.github.io/second-grain-timber/showcase/#case1) uses allocation `ALLOC_20260929T103241_f1495f`. The backing correction above uses transaction `AGENT_LOOP_20260914_144931`. Keep these revisions separate when comparing counts.

| Record | Example |
| --- | --- |
| Seller listing | `120448` |
| Stock instance | `120448_001` |
| Cut part | `120448_001::P01`, from 0 to 2,418.25 mm |
| Parent member | `A_POST_001` |

The verifier checks allocation and geometry identifiers, joins the [cutting ledger](https://github.com/yixumochi/second-grain-timber/blob/main/assets/update/allocation.json) to the [displayed members](https://github.com/yixumochi/second-grain-timber/blob/main/assets/analysis/members.json) by part ID, and compares stock, material and parent IDs.

The ledger contains **156 unique pieces** from **87 source bars**. One piece, `113677_001::P02`, is recorded as surplus. The other **155** appear in the model and map to **125** distinct parent members. Several parts may belong to one parent.

## What the software checks

| Component | Check | Limit |
| --- | --- | --- |
| [Material preparation](../scripts/run_batch.py) | Verify ten image hashes and prepare three galleries with Pillow. | `PREPARED_NOT_RUN` indicates that model inference has not run. |
| [Material hypotheses](../src/grade.py) | Retain conditions and unresolved premises separately from the seller dimensions. | A candidate designation leaves the formal grade unknown. |
| [Allocation replay](../baseline/src/timber_baseline/replay.py) | Rebuild the decision, allocation, graph and analysis inputs. Compare them with saved evidence. | The replay handles one specified missing-host problem. |
| [Archived solver evidence](../baseline/karamba-comparison/compare_results.py) | Check run identity, file hashes, input binding and stored force balance. | The test reads existing solver output. It launches no live solver. |
| [Public site](https://github.com/yixumochi/second-grain-timber) | Compare saved extracts and check navigation in a simulated document. | Browser rendering and live navigation require a separate check. |

The offline report has **10 passing checks and five unresolved questions**. Live structural analysis, material capacity, connection capacity, foundation design and solid-geometry clearance remain open. Engineering approval stays `UNKNOWN`. The replay grants no construction approval.

The website and saved QA agree on **762 listings and 2,161 photos**. The backing replay uses an inventory snapshot with **799 listings**. The public sample manifest draws seller metadata from that inventory and hashes from the three bundled galleries. The review checks the published totals and the sample bytes separately. It did not reprocess the full archive.

## Failure and recovery checks

* **Missing manifest.** A checkout can prepare three explicit listing IDs without a private manifest. Full-batch mode still requires the full manifest and authorized photos.
* **Changed source.** A regression test changes the apparent digest of one image after a successful run. The next invocation hides the stale link and records `SOURCE_CHANGED`. Restoring the original input allows reuse of the verified report.
* **Report write failure.** Injecting an output error leaves the processing status available, records `REPORT_FAILED` and removes the report link from the index. A later run can render the report again.
* **Checkout differences.** The archived checksums depend on exact bytes. [Git attributes](../.gitattributes) specify line endings for the affected paths. The original reference digests remain unchanged. The Python tests were repeated in a fresh working-tree export with automatic line-ending conversion disabled.

The [public sample tests](../tests/test_public_samples.py) use controlled workers for failure handling. The preview check uses the actual public images. No new LLM, GPU inference, Rhino or Karamba run is included.

## Run the checks

Use a fresh Git checkout with Python 3.10 or newer. The baseline suite and the first verification command require only the standard library. Run from the reproduction repository root with Python assertions enabled.

```sh
python -m unittest discover -s baseline/tests -v
python scripts/verify_replay.py
```

To check the materials, install Pillow and leave at least 8 GiB free. The script creates temporary outputs and prints JSON.

```sh
python -m pip install Pillow
python -m unittest discover -s tests -v
python scripts/verify_replay.py --samples
```

For the published ledger check, point `--site` to a local copy of the companion repository. The following assumes sibling checkouts. The tests in the last command require Node.js.

```sh
git clone https://github.com/yixumochi/second-grain-timber.git ../second-grain-timber
python scripts/verify_replay.py --samples --site ../second-grain-timber
node --test ../second-grain-timber/tests/ai-evidence.test.cjs ../second-grain-timber/tests/navigation.test.cjs
```

The reviewed suites passed **43 Python allocation and archived-evidence tests**, **13 Python material tests** and **14 Node tests**. These are software checks. They do not estimate model accuracy.

## Timing scope

The [recorded run](verification-results.json) used Python 3.12.14 on Windows. The script discards one warmup, then times five repetitions of loading the frozen case, building the allocation stage and checking it. Each combined sample measures the three steps together. The timing excludes application startup, file export, photo inference, rendering and external solvers. A one-member reassignment measures the scope of the change. A speedup claim would require an independently timed full recomputation.
