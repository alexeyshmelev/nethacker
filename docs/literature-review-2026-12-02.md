# Learned models or explicit algorithms for NetHack

Updated 2 December 2026, Europe/Moscow.

## Decision

For this source-available project and its limited-compute constraint, begin with source-checked local mechanics, persistent state and uncertainty tracking, and bounded executable skills. Keep explicit interfaces for learned option values, risk estimates and skill proposals. Use language models primarily in development initially. Add runtime inference when its measured decision value justifies its cost.

This is an engineering choice, not a theorem that symbolic or hybrid agents universally outperform learned policies. If a compact pretrained model gives better decisions under the same observations and budget, source availability is no reason to reject it.

The objective remains 60% macro mean progression over all 73 legal identities. Ascension is separate. This review changes no runtime code and supplies no new game score. No training, simulations or benchmark episodes were run.

## Scope and reading method

The review covers 24 distinct papers: four planning foundations, six world-model papers, nine NetHack papers, and five language-agent papers. Three research agents read the specialized groups and directly challenged one another. The primary agent read the planning group, checked primary sources for every cited paper, and audited the central assumptions and protocol differences.

Methods, results, limitations and relevant appendices were read. Titles and abstracts alone were not treated as sufficient evidence. This is a targeted architectural review, not an exhaustive systematic review or an audit of every current public agent. Different versions of the same work count once. The accompanying [reading ledger](evidence/literature-reading-ledger-2026-12-02.json) records identifiers, source URLs, read sections and version distinctions.

## What the theoretical comparison actually is

The proposed alternatives mix independent dimensions. A neural network can select an action deterministically. A specified rules engine can describe stochastic transitions. A planner can use either model and either learned or manually designed value estimates.

Compare these questions separately:

| Component | Available choices |
|---|---|
| Dynamics | Source-checked mechanics, learned approximation, or a mixture with explicit boundaries |
| Hidden-state inference | Exact belief, structured possible-state set, approximate probabilistic filter, or learned recurrent representation |
| Decision value | Search, manual heuristic, learned value function, or a combination |
| Execution | Verified command transaction, direct policy action, or generated program |
| Knowledge acquisition | Source inspection, demonstrations, interaction, pretrained knowledge |
| Resource cost | Development work, training, data generation, online inference, search and evaluation |

### What is possible in principle

For a finite-horizon POMDP with finite state, action and observation spaces, known dynamics and observation model, known initial belief, and bounded expected terminal utility, a deterministic optimal policy exists on belief and remaining horizon. Include accumulated maximum progression in the state when terminal utility depends on that maximum. Early termination can be represented by an absorbing state. [P01](#p01) [P04](#p04)

The controller chooses an action maximizing its true continuation value. This establishes representability and existence, not an inexpensive way to compute that value. A fixed sequence of keys and a memoryless screen-to-action rule are not equivalent to this contingent policy. Additional constraints, such as a separate probability-of-death budget, can change whether a deterministic policy suffices.

A known engine does not reveal the current hidden dungeon, identify every item, or compute an optimal resource trade-off. A hand-written abstraction can omit a decisive state variable. Neither its provenance nor a neural network's capacity provides an automatic correctness guarantee.

### Why learning can help even when rules are known

Learning can amortize expensive inference and planning. A trained option-value estimator may rank a small set of legal strategies more accurately than a manual priority list and much faster than deep search. Dyna, MuZero, Dreamer and TD-MPC2 illustrate different combinations of learning and planning. [P05](#p05) [P07](#p07) [P08](#p08) [P09](#p09)

Training cost and deployment cost are distinct. A useful existing checkpoint may be inexpensive to deploy even if its original training was expensive. Conversely, collecting fewer real transitions does not necessarily mean using less total computation. We should account for all resources relevant to our decision.

### An illustrative model-error bound

The following is our own conservative derivation, checked by a second reviewer. It is not a claimed NetHack measurement or a quotation of MBPO's theorem.

Assume identical initial distributions, action spaces and terminal utility in [0,1]. Suppose the joint next-state/observation kernels of the real and approximate models differ by at most epsilon in total variation, uniformly over states and actions reachable under either compared policy or model. Couple the same history-dependent policy in both models.

For H transitions, the chance of any coupled disagreement is at most 1 - (1 - epsilon)^H, and hence at most min(1, H epsilon). Expected terminal utilities differ by no more than this probability.

If the approximate-model policy is delta-optimal over the same policy class, adding and subtracting approximate-model values gives true regret at most min(1, 2 H epsilon + delta).

These are strong assumptions. Average prediction error on a training distribution does not establish uniform total-variation error. The bound can become uninformative for long games. A source-derived partial model must not be assigned zero error automatically. MBPO's distinct return bounds similarly require control of model error and policy shift. [P10](#p10)

## Evidence that changes the recommendation

### Direct NetHack evidence has the highest relevance

The 2021 challenge favored symbolic entries, but it does not establish a current universal ranking. Later imitation work identifies missing inventory and inadequate history as confounds in teacher–learner comparisons. Improved representations and retention methods produce real neural gains. [P12](#p12) [P15](#p15) [P16](#p16) [P17](#p17)

The final 2026 SOL paper is a useful positive example of learned hierarchy. Its NetHackScore setup restricts actions and randomizes food selection through a wrapper. That protocol does not support a full-keyboard ascension conclusion. [P19](#p19)

Most reviewed NetHack papers measure in-game score. BALROG's progression is a human-milestone-derived proxy, and its reported model protocols also differ from ours. Scores, ascensions and progression must remain separate, as must fixed-character and all-identity evaluations. [P11](#p11) [P18](#p18)

### Better prediction is not automatically better control

In diff History, adding a next-observation prediction objective helps the weaker full-text baseline but hurts the stronger difference-based policy. A world model is useful when it improves relevant decisions, not simply because it predicts more tokens. [P16](#p16)

World Models also documents controllers exploiting inaccuracies in simulated dynamics. For NetHack, the proposed response is to use checked local mechanics where available and keep uncertain prediction horizons short. That response is our design inference, not a guaranteed cure. [P06](#p06) [P10](#p10)

### Language-agent results need protocol qualification

Reflexion's ALFWorld result is accumulated over retries. The reviewed Voyager setup resurrects the agent while retaining inventory. Both offer useful development ideas, but neither establishes permanent-death reliability. SayCan's grounding is a learned feasibility estimate, not a correctness certificate. [P21](#p21) [P22](#p22) [P23](#p23)

Valmeekam and colleagues show both weak direct planning and useful heuristic proposals for their tested 2023 models. It would be wrong to turn that into an impossibility claim about all language models or later systems. [P24](#p24)

### The reported compute is material

| Study and setting | Reported training resources | Interpretation |
|---|---|---|
| DreamerV3, Minecraft | 100 million steps, 64 environment instances, about 8.9 A100 GPU-days per run | Actor inference later avoids lookahead, but the learning process is substantial. |
| SOL, NetHackScore | 30 billion steps, one V100 32 GB, 48 CPUs, about 14 days per job | Strong hierarchy evidence under a different action protocol. |
| TD-MPC2, largest multitask model | 33 RTX 3090 GPU-days on an existing 545-million-transition dataset | Dataset-generation cost is additional. |

Sources: [P08](#p08), [P19](#p19), [P09](#p09). These are different tasks and hardware, not a controlled efficiency ranking or a forecast of our hardware requirements.

## Agent discussion and resolved objections

| Initial proposition | Objection raised in review | Resulting decision |
|---|---|---|
| Source availability makes manual planning best | Exact dynamics still leave costly belief and value computation | Keep learned option values eligible. Do not equate exact rules with optimal priorities. |
| A world-model objective should improve agents | NetHack's prediction-loss ablation has opposite effects in different representations | Add prediction only for a named decision need, then test that effect. |
| Conservative guards should block unknown actions | A risky action can be the only chance of avoiding otherwise certain failure | Separate interface validity, known impossibility, unknown state and risk preference. |
| Long-horizon language-agent success transfers directly | Retries, resurrection and high-level controls change the task | Borrow skill-library ideas while preserving NetHack's evaluation conditions. |
| A hybrid is theoretically best | Added components can introduce cost, integration bugs and model error | Treat each component as optional and require incremental benefit. |

The most important counterexample is an already-trained compact model that ranks valid strategic options better than a manual rule or affordable search. Such a model could be the right choice even under a small runtime budget.

## Architecture recommendation

| Component | Initial implementation | Possible learned contribution |
|---|---|---|
| Observation and memory | Typed public facts with provenance, freshness and explicit unknowns | Propose interpretations, with checked updates to authoritative state |
| Mechanics | Versioned local transition and precondition models, including consumable effects | Cover a measured gap without silently replacing checked rules |
| Uncertainty | Possible-state sets and probability intervals, refined by observations | Calibrated priors or approximate belief compression |
| Strategic planning | Bounded task hierarchy and explicit resource dependencies | Rank feasible options by expected continuation value |
| Tactical decisions | Short, bounded calculations using the relevant local model | Terminal values, threat estimates and search guidance |
| Command execution | Single-owner transactions and observed-effect checks | Propose a skill, never silently assume its success |
| Skill development | Source review, manual traces, focused fixtures | Suggest missing skills and code from failure evidence |

Source-checked is a provenance claim, not a proof of complete correctness. Rules can be mistranslated or omit interactions. A verified planner is sound relative to its model, and the parser and executor need their own checks.

A hard guard should reject a verified contract violation or known inapplicable operation. It should not encode every cautious preference as a prohibition. Uncertain actions must remain representable when they have positive survival or progression value. A hypothetical unidentified potion may be preferable when every known alternative leads to certain death.

Explicit unknowns also need not become an enormous exact probability table. A set of plausible item identities, observed facts, and bounded probability estimates may be a useful initial approximation. Its limitations must be visible to the planner.

## Development decision under the current CPU constraint

1. Complete the skill dependency graph and observation contracts by reading the pinned source.
2. Walk through success, refusal, interruption and recovery paths before runtime edits.
3. Reuse existing executors and run only checks affected by the smallest new integration.
4. Establish legal skill activation with focused evidence before broad performance measurement.
5. Consider learning first for an unresolved value-ranking problem, preferably using existing trajectories or a suitable checkpoint.
6. Compare one added component at a time under matched observations, budgets and episode membership.
7. Promote performance only on complete declared comparisons. Keep ascensions, per-identity behavior and rare fatal regressions in the report.

The model alternatives are hypotheses. Candidate A is the source-checked hierarchy with specified priorities. Candidate B uses the same skills and observations with a learned option-value selector. Candidate C adds a narrowly justified predictive model. They are not three training jobs scheduled by this document.

A runtime model should become preferred when its incremental benefit survives a matched held-out comparison, its inference budget is acceptable, and coverage/failure analysis is adequate. The previous all-identity baseline remains the reference until new evidence changes it.

No paper in this review proves 60% mean progression for our bot, and the review does not certify first place.

## Paper-by-paper reading record

### Planning foundations

#### P01

Leslie Pack Kaelbling, Michael L. Littman, Anthony R. Cassandra. **Planning and Acting in Partially Observable Stochastic Domains**. Artificial Intelligence 101(1–2), 99–134, 1998. Identifier: 10.1016/S0004-3702(98)00023-X.

[Primary full text](https://people.csail.mit.edu/lpk/papers/aij98-pomdp.pdf). Read: Sections 2–4 and 6–7, belief update, finite-horizon policies, witness method and limitations.

Belief states summarize history. Exact-model planning can optimize contingent actions, but state estimation and policy computation are expensive. An existence result for an ideal model is not a cheap solver or a guarantee for a hand-written abstraction.

#### P02

Kutluhan Erol, James Hendler, Dana S. Nau. **HTN Planning: Complexity and Expressivity**. AAAI-94, 1994. Identifier: AAAI94-173.

[Primary full text](https://cdn.aaai.org/AAAI/1994/AAAI94-173.pdf). Read: All six pages, particularly decidability theorems and restrictions on task networks.

Task decomposition expresses useful constraints, but unrestricted hierarchical planning can be undecidable. Acyclic task methods restore decidability. Hierarchy alone supplies neither computational efficiency nor a winning NetHack policy.

#### P03

Jörg Hoffmann, Bernhard Nebel. **The FF Planning System: Fast Plan Generation Through Heuristic Search**. Journal of Artificial Intelligence Research 14, 253–302, 2001. Identifier: JAIR 14 (2001), 253–302.

[Primary full text](https://www.cs.toronto.edu/~sheila/2542/s14/A1/hoffmannebel-FF-jair01.pdf). Read: Sections 2–6, 8.2–8.3 and conclusions.

Relaxed-plan heuristics and selective search solve many classical planning instances quickly. Resource-related dead ends expose weaknesses. Fully observed deterministic planning and its model-relative guarantees do not directly cover NetHack.

#### P04

David Silver, Joel Veness. **Monte-Carlo Planning in Large POMDPs**. Advances in Neural Information Processing Systems 23, 2010. Identifier: NIPS 2010, title and authors verified.

[Primary full text](https://davidstarsilver.wordpress.com/wp-content/uploads/2025/04/monte-carlo-planning-in-large-pomdps.pdf). Read: Sections 2–5, algorithm, convergence assumptions, particle approximation and experiments.

POMCP combines history-tree search with particle beliefs using a generative simulator. Domain knowledge can reduce required search. The convergence claim assumes the correct belief and sufficient simulation. Finite budgets and particle impoverishment remain.

### World models

#### P05

Richard S. Sutton. **Dyna, an Integrated Architecture for Learning, Planning, and Reacting**. ACM SIGART Bulletin 2(4), 160–163, 1991. Identifier: 10.1145/122344.122377.

[Primary full text](https://scispace.com/pdf/integrated-architecture-for-learning-planning-and-reacting-3v1an0fxqi.pdf). Read: All four pages, Figure 2 and Sections 1–4.

Integrates real experience, learned dynamics, simulated experience and reactive decisions. The architecture paper supplies no NetHack result. Hidden state and large representations remain practical problems.

Version note: The mirror's outer title is incorrect. The scanned paper title and journal footer identify the 1991 Dyna article.

#### P06

David Ha, Jürgen Schmidhuber. **Recurrent World Models Facilitate Policy Evolution**. NeurIPS 2018, 2018. Identifier: arXiv:1809.01999.

[Primary full text](https://papers.nips.cc/paper_files/paper/2018/file/2de5d16682c3c35007e4e92982f1a2ba-Paper.pdf). Read: Sections 2–4.2 and Tables 1–2.

A visual encoder, recurrent predictor and small controller can learn useful behavior. Doom experiments expose exploitation of prediction errors. Success in the learned simulator can disagree sharply with success in the actual game.

Version note: The earlier World Models preprint is not counted as another paper.

#### P07

Julian Schrittwieser et al.. **Mastering Atari, Go, chess and shogi by planning with a learned model**. Nature 588, 604–609, 2020. Identifier: 10.1038/s41586-020-03051-4 / arXiv:1911.08265.

[Primary full text](https://arxiv.org/pdf/1911.08265). Read: Sections 3–4, Appendix A, training and compute description.

MuZero combines learned reward, policy and value predictions with tree search. It need not reconstruct every observable detail. This version does not resolve general imperfect-information stochastic planning. Large training allocations are not our deployment budget.

Version note: Read arXiv v2 and verified Nature publication metadata.

#### P08

Danijar Hafner, Jurgis Pasukonis, Jimmy Ba, Timothy Lillicrap. **Mastering diverse control tasks through world models**. Nature 640, 647–653, 2025. Identifier: 10.1038/s41586-025-08744-2.

[Primary full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC12003158/pdf/). Read: Learning algorithm, evaluation, Minecraft protocol and Extended Data Table 2.

DreamerV3 trains an actor through imagined experience and uses it without online lookahead. All ten Minecraft training runs eventually discover diamonds. The Minecraft recipe uses 100 million steps per run, abstract crafting and intermediate rewards. Discovery across runs is not perfect episode success.

Version note: Final 2025 methods and compute verified separately from the older 2024 manuscript. Counted once.

#### P09

Nicklas Hansen, Hao Su, Xiaolong Wang. **TD-MPC2: Scalable, Robust World Models for Continuous Control**. ICLR 2024, 2024. Identifier: ICLR 2024 conference paper cf73d57b6dcda32b293df7c2d5341f49.

[Primary full text](https://proceedings.iclr.cc/paper_files/paper/2024/file/cf73d57b6dcda32b293df7c2d5341f49-Paper-Conference.pdf). Read: Sections 2–4.1, Table 1, Figures 7–9 and protocol appendices.

Combines local latent-space planning, learned terminal values and a policy prior across continuous-control tasks. Normalized control scores are not NetHack progression. Training on an existing dataset does not include its collection cost.

#### P10

Michael Janner, Justin Fu, Marvin Zhang, Sergey Levine. **When to Trust Your Model: Model-Based Policy Optimization**. NeurIPS 2019, 2019. Identifier: arXiv:1906.08253.

[Primary full text](https://proceedings.neurips.cc/paper/2019/file/5faf461eff3099671ad63c6f3f094f7f-Paper.pdf). Read: Sections 4–6, Theorems 4.1–4.3, algorithms and experiments.

Short model rollouts from real replay states improve sample efficiency. The return bounds depend on model error and policy shift. The initial bound favors zero rollout. Practical use relies on empirical generalization estimates, not an automatic safety certificate.

### NetHack evidence

#### P11

Heinrich Küttler et al.. **The NetHack Learning Environment**. NeurIPS 2020, 2020. Identifier: arXiv:2006.13760.

[Primary full text](https://papers.nips.cc/paper/2020/file/569ff987c643b4bedf504efda8f786c2-Paper.pdf). Read: Sections 2.2–2.5 and 3–3.1.

Establishes a fast, stochastic and partially observed benchmark. Billion-step recurrent baselines chiefly learn early-game tasks. Reduced-action baseline tasks and raw score do not constitute full-game ascension or our all-identity progression protocol.

#### P12

Eric Hambro et al.. **Insights from the NeurIPS 2021 NetHack Challenge**. NeurIPS 2021 Competition and Demonstration Track, PMLR 176, 41–52, 2022. Identifier: arXiv:2203.11889.

[Primary full text](https://proceedings.mlr.press/v176/hambro22a/hambro22a.pdf). Read: Sections 2.1–2.4, 3.1–3.3 and 4.2.1–4.2.3.

The top three overall entries were symbolic. The neural-track winner was hybrid. No competition entrant ascended. Historical competition evidence is not a theorem or a current leaderboard. Development effort and prior knowledge were not controlled.

#### P13

Eric Hambro, Roberta Raileanu, Danielle Rothermel, Vegard Mella, Tim Rocktäschel, Heinrich Küttler, Naila Murray. **Dungeons and Data: A Large-Scale NetHack Dataset**. NeurIPS 2022 Datasets and Benchmarks, 2022. Identifier: arXiv:2211.00539.

[Primary full text](https://papers.neurips.cc/paper_files/paper/2022/file/9d9258fd703057246cb341e615426e2d-Paper-Datasets_and_Benchmarks.pdf). Read: Sections 4–6, especially 6.1 and Table 2.

Releases human and AutoAscend trajectories and evaluates imitation, offline RL and online combinations. Human recordings lack action labels. Teacher dataset returns and newly evaluated learner returns are not matched reruns.

#### P14

Ulyana Piterbarg, Lerrel Pinto, Rob Fergus. **NetHack is Hard to Hack**. NeurIPS 2023, 2023. Identifier: arXiv:2305.19240v2.

[Primary full text](https://arxiv.org/html/2305.19240v2). Read: Sections 3–6, Table 2 and Appendices D and F.

Strategy labels and hierarchical cloning help selected architectures. The tested neural policies remain below AutoAscend. Compute and information representation constrain this result. A selected best-seed diagnostic is distinct from averaging training seeds.

#### P15

Jens Tuyls, Dhruv Madeka, Kari Torkkola, Dean P. Foster, Karthik Narasimhan, Sham Kakade. **Scaling Laws for Imitation Learning in Single-Agent Games**. Transactions on Machine Learning Research, December 2024, 2024. Identifier: arXiv:2307.09423v3.

[Primary full text](https://arxiv.org/html/2307.09423v3). Read: Sections 3–7, Table 2 and Appendix G.2.

Data, model size and compute produce empirical scaling trends. Longer histories and inventory information improve imitation loss. Teacher and learner information must be matched. Human-Monk scores and fitted scaling laws do not establish all-identity progression.

Version note: The 2023 title was Scaling Laws for Imitation Learning in NetHack. Use final v3 values and count the versions once.

#### P16

Ulyana Piterbarg, Lerrel Pinto, Rob Fergus. **diff History for Neural Language Agents**. ICML 2024, PMLR 235, 40843–40868, 2024. Identifier: arXiv:2312.07540v3.

[Primary full text](https://arxiv.org/html/2312.07540v3). Read: Sections 3–5, Table 1 and Appendices F.1 and G.1.4.

Encoding observation changes improves neural policies. Adding observation prediction helps the full-text baseline but hurts the stronger diff-history variant. Pretraining, repeated epochs and selected history horizons complicate simple action-label efficiency comparisons.

#### P17

Maciej Wołczyk et al.. **Fine-tuning Reinforcement Learning Models is Secretly a Forgetting Mitigation Problem**. ICML 2024, PMLR 235, 53039–53078, 2024. Identifier: arXiv:2402.02868v3.

[Primary full text](https://arxiv.org/html/2402.02868v3). Read: Sections 2–5 and Appendices B.1 and C.

Preserving pretrained behavior during fine-tuning improves Human-Monk score from roughly 5,000 to over 10,000. Large pretraining and critic warm-up precede improvement. One-character score and saved-state diagnosis do not establish ascension.

#### P18

Davide Paglieri et al.. **BALROG: Benchmarking Agentic LLM and VLM Reasoning On Games**. ICLR 2025, 2025. Identifier: arXiv:2411.13543v2.

[Primary full text](https://proceedings.iclr.cc/paper_files/paper/2025/file/f0b1515be276f6ba82b4f2b25e50bef0-Paper-Conference.pdf). Read: Sections 3–6 and Appendix F, especially Tables 14–15.

Introduces a human-milestone-based NetHack progression metric and finds weak NetHack performance for its tested LLM/VLM agents. Mostly zero-shot 2024-model configurations over five seeds are not limits on later agents or our all-73-identity protocol.

#### P19

Mikael Henaff, Scott Fujimoto, Michael Matthews, Michael Rabbat. **Scalable Option Learning in High-Throughput Environments**. ICML 2026, PMLR 306, 42722–42761, 2026. Identifier: arXiv:2509.00338v3.

[Primary full text](https://arxiv.org/html/2509.00338v3). Read: Sections 3 and 5.1 and Appendices A, B.5, C.2 and E.1–E.3.

Learned options and their controller beat flat baselines on NetHackScore with positive scaling over 30 billion frames. Restricted actions and wrapper-assisted eating differ from full NetHack. No matched AutoAscend or 60% progression result is reported.

Version note: Use final four-author 2026 version, 30 billion frames and about 35x throughput, not the earlier three-author 2025 draft.

### Language agents

#### P20

Shunyu Yao et al.. **ReAct: Synergizing Reasoning and Acting in Language Models**. ICLR 2023, 2023. Identifier: arXiv:2210.03629v3.

[Primary full text](https://arxiv.org/html/2210.03629v3). Read: Sections 2–4, Tables 3–5, Appendix A.1 and prompt examples.

Interleaving reasoning, actions and observations improves the tested language and interactive tasks. Frozen large-model knowledge, demonstrations and high-level text actions are inputs. It is not a sound transition model.

#### P21

Noah Shinn, Federico Cassano, Ashwin Gopinath, Karthik Narasimhan, Shunyu Yao. **Reflexion: Language Agents with Verbal Reinforcement Learning**. NeurIPS 2023, 2023. Identifier: arXiv:2303.11366 / conference PDF.

[Primary full text](https://proceedings.neurips.cc/paper/2023/file/1b44b878bb782e6954cd888628510e90-Paper-Conference.pdf). Read: Sections 3–5, Figure 3 and Appendix B.

Verbal feedback stored between attempts improves task completion. ALFWorld reaches 130 of 134 tasks cumulatively over twelve trials. Repeated attempts are not first-attempt or permanent-death survival. Reflection correctness is not guaranteed.

Version note: Author list follows the conference PDF, which differs from later arXiv metadata.

#### P22

Guanzhi Wang et al.. **Voyager: An Open-Ended Embodied Agent with Large Language Models**. Transactions on Machine Learning Research, March 2024, 2024. Identifier: arXiv:2305.16291v2.

[Primary full text](https://arxiv.org/html/2305.16291v2). Read: Sections 2–4, Tables 1–2 and Appendices A.4–A.6 and B.1–B.4.

Language-model-generated executable skills, retrieval and feedback enable cumulative Minecraft exploration. The reviewed setup uses high-level Mineflayer controls and resurrection with preserved inventory. It does not demonstrate NetHack-like survival.

Version note: Read October 2023 arXiv v2. Publication venue verified separately. Do not mix its item-count ratios with revised TMLR values.

#### P23

Michael Ahn et al. (alphabetical paper author order). **Do As I Can, Not As I Say: Grounding Language in Robotic Affordances**. CoRL 2022, PMLR 205, 287–318, published 2023, 2023. Identifier: arXiv:2204.01691v2.

[Primary full text](https://arxiv.org/html/2204.01691v2). Read: Sections 3–5 and 8, Table 2 and Appendix C.2.

SayCan combines language relevance with learned skill feasibility to choose executable robot behaviors. Feasibility is an estimate, not a proof. Pretrained robot skills and their substantial data and training cost are prerequisites.

Version note: PMLR metadata orders Brian Ichter first. The read PDF lists authors alphabetically beginning with Michael Ahn.

#### P24

Karthik Valmeekam, Matthew Marquez, Sarath Sreedharan, Subbarao Kambhampati. **On the Planning Abilities of Large Language Models: A Critical Investigation**. NeurIPS 2023, 2023. Identifier: arXiv:2305.15771.

[Primary full text](https://papers.neurips.cc/paper_files/paper/2023/file/efb2072a358cefb75886a315a6fcf880-Paper-Conference.pdf). Read: Sections 3–5, Tables 1–4 and validation protocols.

The tested models often fail direct classical planning, but generated proposals can help a sound planner or external verifier. These are 2023 models and fully observed deterministic tasks. Reduced search steps do not include language-model inference cost.
