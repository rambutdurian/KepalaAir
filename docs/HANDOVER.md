# KepalaAir – Handover and Work Split

Last updated: 8 Dec 2026, 10:30 pm. Read this first if you are picking up the project. Then read `README.md`, `docs/architecture.md` and `docs/mqtt_protocol.md`, in that order.

## 1. Where the project stands

| Area | State | Verified how |
|---|---|---|
| Architecture, protocol, hardware docs and diagrams | Done | Reviewed |
| Cloud: ingest, hazard engine, MongoDB store, Flask API, SSE | Done | 29 pytest tests pass |
| Mosquitto with TLS, passwords and ACL | Done | End-to-end run on a real broker: EVACUATE in about 7 ms, ACL denies `upstream` → `alert` |
| Dashboard | Done | Run against the simulator |
| Simulator (`tools/simulate.py`) | Done | Interactive and `--auto` modes |
| Upstream and downstream firmware | **Written, not yet compiled** | Only the C++ detector has been compiled (g++) and checked against the shared vectors |
| GCP VM deployment | **Not done** | `docs/deployment.md` + `cloud/deploy/setup_vm.sh` are ready |
| Hardware build, calibration, validation runs | **Not done** | Templates are in `docs/calibration.md` and `docs/test_results.md` |
| Report | Outline done; the team report doc has every heading in place (cover with GitHub link, numbered sections 1–9 with all subsections, unnumbered References and Appendices). No body text yet | `docs/report_outline.md` says what goes under each heading |
| Video | **On hold by team decision** until the hardware works and the report is drafted | Script and shot list will be written then |

## Next actions (in order)

1. **Build both firmware projects** (`pio run` in `firmware/upstream` and `firmware/downstream`) and fix compile errors. Target: 10 Dec.
2. **Create the GCP VM** with `docs/deployment.md`, then point `tools/simulate.py` at it and check the online dashboard.
3. Flash both boards and connect them to the VM over TLS. Target: 12 Dec.
4. In the report doc: refresh the table of contents, then start writing sections 2, 3 and 4 (the design is fixed).
5. Later: video script and shot list, once items 1–3 work.

**Most urgent risk:** the firmware has never been built. Run `pio run` in `firmware/upstream` and `firmware/downstream` **first**, before buying anything else, and fix any compile errors early.

## 2. Work split

The split follows the system boundary. `docs/mqtt_protocol.md` is the contract between the two sides. **Neither member changes a topic or payload without telling the other.**

Member B carries the hardware risk and the physical demo, so Member A takes the data analysis and the video script to keep the load even.

| Responsibility | **Member A – Cloud, data and report lead** | **Member B – Hardware, firmware and demo lead** |
|---|---|---|
| Cloud and dashboard | Lead: GCP VM, Mosquitto, ingest, API, dashboard, HTTPS | Support |
| Hardware and firmware | Integration support (MQTT/TLS problems, broker logs) | Lead: parts, wiring, compile and fix both firmware projects, river model |
| Calibration and validation | Logging, CSV processing, graphs, statistics for Section 7 | Experimental setup and running every test |
| Cloud failure tests | Lead (ingest restart, ACL, early ALL-CLEAR, replay, DB reset) | Physical failure tests (power cut, reboot, broker down) |
| Report | Sections 2, 4, 5, 6, 8, front matter, references; helps with 7 | Sections 3 and 7, photos, wiring figures |
| Video | Script and storyboard (lead), dashboard and architecture recording, captions, review | Filming the physical demo, video editing (lead) |
| Shared | Introduction, conclusion, proofread, link check, final submission | Same |

Swap the columns if the other person is the one holding the hardware. The point is that **one person owns each half end to end**.

### Where each rubric mark comes from

| Rubric component | Marks | Evidence | Owner |
|---|---|---|---|
| Design and implementation | 35 | Report sections 2–5 and 7, the GitHub repo, the physical demo | Both |
| Technical documentation | 35 | The whole report, diagrams, sensor justification, references, README | A leads, B for hardware |
| SDG 11 impact and innovation | 10 | Report sections 6 and 8 | A |
| Video | 20 | The YouTube demo | B leads, A scripts |

## 3. Timeline to 3 Jan 2027

Start writing report sections 2, 3 and 4 now, since the design is fixed. Record usable footage throughout development instead of waiting for the end.

| Dates | Member A | Member B | Joint checkpoint |
|---|---|---|---|
| 9–10 Dec | Create the GCP VM, run `setup_vm.sh`; simulator → real broker → online dashboard | `pio run` both firmware projects and fix compile errors; order parts | **10 Dec:** both firmware projects compile |
| 11–12 Dec | Help with TLS/broker issues; start report section 2 | Flash both boards; connect to the VM over TLS | **12 Dec:** both boards connected to GCP over TLS |
| 13–19 Dec | Cloud failure tests, dashboard tidy-up, HTTPS decision; draft sections 2 and 4 | Wire the downstream node (siren, LEDs, servo, WL3); upstream strips and rain; draft section 3 | **13 Dec:** real upstream readings on the dashboard. **19 Dec:** full bench surge → siren → dashboard → ACK → ALL-CLEAR |
| 20–22 Dec | Calibration fit and graphs; video script and storyboard | Build the river model; calibrate strips; freeze `config.h` | **22 Dec:** thresholds frozen, tag `v0.9` |
| 23–28 Dec | Process validation CSVs, statistics and graphs; screenshots; sections 5, 6, 8 | Validation runs (≥10 surges, ≥5 of each false-alarm type); physical failure tests; photos | **28 Dec:** `docs/test_results.md` complete |
| 29–30 Dec | Assemble the full report draft; record dashboard parts of the video | Film the physical demo; rough cut of the video | **30 Dec:** report draft and video rough cut |
| 31 Dec–1 Jan | Final report edits, references | Final video edit; upload unlisted | **1 Jan:** content freeze; video uploaded |
| 2 Jan | Proofread; check links in a private window | Same | Tag `v1.0.0` |
| 3 Jan | **Submit the PDF on eLEARN@USM by midday**, well before the 11:59 pm deadline | | |

## 4. How to continue working

- **Repo:** https://github.com/rambutdurian/KepalaAir. Clone it, branch per task (`fw-downstream`, `report-sec3`, …), and merge to `main` when it works.
- **Never commit** `secrets.h`, `.env` or the certificate private keys. They are in `.gitignore`. Keep checking `git status` before every commit.
- **Run the tests** before pushing cloud changes: `cd cloud && PYTHONPATH=. python -m pytest -q ../tests`.
- **Data:** calibration CSVs go in `experiments/calibration/`, final result CSVs in `experiments/validation/`. Naming rules are in `experiments/README.md`.
- **Changing thresholds:** edit `firmware/upstream/include/config.h`, then regenerate the vectors (`tools/make_vectors.py`) so the Python and C++ checks still agree.
- **If you get stuck on the protocol:** `docs/mqtt_protocol.md` is the source of truth. The code follows it, not the other way round.

## 5. Open decisions
- HTTPS for the dashboard: a free domain plus Let's Encrypt, or document plain HTTP as a known limitation.
- Video length: the brief gives no limit, so confirm with the lecturer (aim for 5–7 minutes).
- Whether to keep the VM running after submission so the dashboard link works for marking. The e2-small costs about USD 15 a month, so check your credits.
