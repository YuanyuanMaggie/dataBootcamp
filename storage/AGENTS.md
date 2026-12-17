# Storage Engineering Lab — Agent Instructions

## Objective
Build minimal, correct, reproducible storage prototypes for learning and evidence-based engineering decisions.

## Environment
- Ubuntu Linux VM, Python 3, Git.
- Use Python standard library unless additional dependencies are approved.
- Keep historical day directories unchanged.

## Safety
- Synthetic data only. No employer code, secrets, or proprietary datasets.
- No sudo, raw block-device writes, global drop_caches, or destructive commands.
- No cloud resources, external network actions, dependency installation, or paid services without approval.
- Write only to approved experiment directories.

## Engineering Workflow
1. Read the experiment specification.
2. Propose a minimal implementation plan before editing.
3. Implement correctness tests and benchmark code.
4. Run correctness tests before performance measurements.
5. Preserve raw results, errors, parameters, versions, and reproduction commands.
6. Explain critical code paths and present the diff for human review.

## Evidence Rules
- Never fabricate results or assume that passing tests prove durability.
- Separate application completion, guest block I/O, and physical storage durability.
- Record wall time, user/system CPU time, throughput, and relevant latency percentiles.
- Compare equivalent workloads and explicitly identify differences in guarantees.
- State limitations, counterexamples, and untested failure modes.

## Human Approval
The human owns acceptance criteria, durability contracts, final decisions, and approval of risky operations.