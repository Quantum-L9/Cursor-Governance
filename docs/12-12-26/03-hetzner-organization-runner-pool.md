**Bottom Line:** Register Hetzner as an organization-level GitHub Actions runner pool, then redirect compute-heavy jobs through your existing `l9-ci-core` workflows. Keep GitHub responsible for orchestration, PR checks, merge gates and evidence collection.

I've inspected the current main branches of your CI repositories. **There is a concrete upstream integration point already in place.** You do not need another CI platform, repository, scheduler or execution framework.

## **1. Where to integrate**

These are actual findings from your repositories, not proposed file names.

| Existing workflow                                                                                                                                                                      | Current runner  | Proposed treatment                          |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- | ------------------------------------------- |
| [Core: org-ci.yml](https://github.com/Quantum-L9/l9-ci-core/blob/d9365490252bb80f5cd9b6df21819caf2287ce25/.github/workflows/org-ci.yml?utm_source=chatgpt.com)                         | `ubuntu-24.04`  | Selectively offload expensive jobs          |
| [Core: nightly-deep.yml](https://github.com/Quantum-L9/l9-ci-core/blob/d9365490252bb80f5cd9b6df21819caf2287ce25/.github/workflows/nightly-deep.yml?utm_source=chatgpt.com)             | `ubuntu-latest` | Priority migration                          |
| [Core: nightly-full-suite.yml](https://github.com/Quantum-L9/l9-ci-core/blob/d9365490252bb80f5cd9b6df21819caf2287ce25/.github/workflows/nightly-full-suite.yml?utm_source=chatgpt.com) | `ubuntu-24.04`  | Priority migration                          |
| [Core: central-semgrep.yml](https://github.com/Quantum-L9/l9-ci-core/blob/d9365490252bb80f5cd9b6df21819caf2287ce25/.github/workflows/central-semgrep.yml?utm_source=chatgpt.com)       | `ubuntu-24.04`  | Migrate active consumers after verification |
| [CG: l9-lint-test.yml](https://github.com/Quantum-L9/Cursor-Governance/blob/25363194cb740e97f596e40068434e92f9cb3776/.github/workflows/l9-lint-test.yml?utm_source=chatgpt.com)        | `ubuntu-latest` | Additional migration candidate              |
| [SDK: l9-self-ci.yml](https://github.com/Quantum-L9/l9-ci-sdk/blob/0ce94d7dff969cc0dc2c5474875ed33774ef796a/.github/workflows/l9-self-ci.yml?utm_source=chatgpt.com)                   | `ubuntu-latest` | Additional migration candidate              |

Core's `org-ci.yml` alone contains nine jobs explicitly assigned to GitHub-hosted runners, including CodeQL, Gitleaks, package audits, Biome and repository analysis.

**The primary opportunity is changing where existing workflows execute, not changing what they execute.**

## **2. Target architecture**

**Quantum-L9 repositories**

Existing PRs, schedules and required checks

**l9-ci-core**

Existing workflows · verification contracts · scheduling

**GitHub hosted**

Orchestration, privileged operations and untrusted workloads

**Hetzner C1**

Isolated CI compute pool

Worker 1

Worker 2

Worker 3

Worker 4

**Existing L9 assurance and intelligence machinery**

Same checks, receipts, artifacts and failure analysis

Four worker slots illustrated. Actual capacity remains to be established.

## **3. What you need to do on Hetzner**

First, establish available compute capacity. Using your existing C1 SSH alias, run this read-only diagnostic from your terminal:

```
ssh c1 'echo "=== CPU ==="; lscpu; echo "=== MEMORY ==="; free -h; echo "=== DISK ==="; df -h; echo "=== LOAD ==="; uptime; echo "=== VIRTUALIZATION ==="; ls -l /dev/kvm 2>/dev/null'
```

This establishes the preliminary hardware profile.

Then provision isolated Ubuntu 24.04 runner environments on C1, preferably disposable virtual machines rather than persistent processes running directly on the production host.

## **4. Register the compute pool with GitHub**

Go to [Quantum-L9 organization runner settings](https://github.com/organizations/Quantum-L9/settings/actions/runner-groups?utm_source=chatgpt.com).

Create a runner group with these proposed settings:

| Setting                   | Value                         |
| ------------------------- | ----------------------------- |
| Group                     | `l9-ci-compute`               |
| Custom label              | `l9-linux-x64`                |
| Repository access         | Selected private repositories |
| Initial repository        | `l9-ci-core`                  |
| Operating system          | Ubuntu 24.04                  |
| Initial concurrency       | One or two isolated workers   |
| Production network access | Denied                        |

Then open [organization runners](https://github.com/organizations/Quantum-L9/settings/actions/runners?utm_source=chatgpt.com), select **New self-hosted runner**, and follow GitHub's Linux installation and registration instructions inside each isolated runner environment.

GitHub natively supports organization-level runner groups and label-based workload routing.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs+2



Each runner handles one job at a time. Adding runners increases concurrency without requiring workflow redesign.

## **5. The highest-leverage change in Core**

This is particularly interesting given what you've already built.

Your [nightly-full-suite.yml](https://github.com/Quantum-L9/l9-ci-core/blob/d9365490252bb80f5cd9b6df21819caf2287ce25/.github/workflows/nightly-full-suite.yml?utm_source=chatgpt.com#L97-L145) already:

- Builds a matrix of enrolled repositories.
- Checks out their exact revisions.
- Invokes the existing repository verification action.
- Executes their full test suites.
- Enforces verification outcomes.

At line 101, it currently declares:

```
runs-on: ubuntu-24.04
```

The proposed compute-routing change is:

```
runs-on:
  group: l9-ci-compute
  labels: l9-linux-x64
```

Once the runners are registered and qualified, **this single routing change can move the central nightly full-suite matrix onto Hetzner.**

No individual repository changes are necessary for the jobs actually executed by that matrix.

Keep the planning job on GitHub-hosted compute initially.

## **6. Leverage your existing organizational machinery**

I also verified these existing integration mechanisms:

| Existing capability                        | How to leverage it                           |
| ------------------------------------------ | -------------------------------------------- |
| Core canonical CI entrypoint               | Centralize heavy PR-job routing              |
| Core nightly full-suite matrix             | Offload organization-wide test execution     |
| Core nightly dispatch                      | Preserve change-gated scheduling             |
| Core repository verification action        | Preserve all existing verification contracts |
| Core binding convergence                   | Advance supported declared consumer bindings |
| Repository factory canonical CI enrollment | Preserve centralized CI for new repositories |

Your repository factory's [canonical_ci.py](https://github.com/Quantum-L9/l9-repo-template/blob/13ad0e40e240367a238e824fca743bbd13c5fde8/scripts/birth-runner/canonical_ci.py?utm_source=chatgpt.com#L53-L70) explicitly identifies Core's `org-ci.yml` on `refs/heads/main` as the canonical required workflow.

That creates an organization-wide leverage point for repositories correctly enrolled in the required-workflow ruleset.

One important distinction: the nightly dispatcher also triggers repository-owned workflows. Changing the dispatcher runner alone will **not** relocate those downstream jobs. Their actual execution workflows must be addressed separately.

## **7. Activation sequence**

**1**

Phase 1

**Provision and qualify**

Establish C1 capacity, isolation, runner registration and toolchain compatibility.

**2**

Phase 2

**Nightly offload**

Migrate Core's full-suite matrix and deep tests. Compare results with hosted execution.

**3**

Phase 3

**PR acceleration**

Migrate selected expensive jobs in org-ci.yml after qualifying security and check equivalence.

**4**

Phase 4

**Expand coverage**

Address remaining repository-owned heavy workflows and propagate through existing mechanisms.

**5**

Phase 5

**Optimize**

Tune concurrency, prebuilt images, dependency caches and measured compute utilization.

GitHub currently confirms that self-hosted runner compute is free. Artifact and storage charges can still apply.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs



## **8. Ownership and scope**

| Component               | Responsibility                                |
| ----------------------- | --------------------------------------------- |
| Hetzner                 | Physical compute                              |
| GitHub Actions          | Job scheduling and orchestration              |
| `l9-ci-core`            | Central workflow routing                      |
| `l9-ci-sdk`             | Existing CI execution capabilities, unchanged |
| `l9-observability-core` | Existing telemetry, where applicable          |
| `l9-assurance`          | Existing assurance, unchanged                 |

I see no demonstrated need for a new repository, semantic primitive, custom scheduler, Kubernetes cluster or `.github` PR for the initial pilot.

## **Devil's Advocate**

There are two important risks.

First, C1 hosts your Graphiti Memory infrastructure. CI workloads must not have access to production containers, host credentials, Docker sockets or Memory's private network. GitHub specifically warns about persistent self-hosted runner compromise.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs



Second, I discovered that Core's existing verification workflow can use `sudo` to configure apt and install dependencies. Simply installing the runner directly on C1 would expose the production host to changes initiated by CI jobs. Isolated disposable execution environments are therefore essential.

**Outstanding verification:** C1's hardware capacity, live runner settings, actual ruleset enrollment, canonical projection compatibility and hosted-versus-self-hosted execution equivalence remain unverified. Nothing has been deployed.

## **Next Highest Leverage Move**

Run the C1 diagnostic. Based on its output, determine how many isolated workers the machine can safely support.

Then assign the existing CI CTO a tightly scoped **Hetzner CI Compute Activation Campaign**, starting with `l9-ci-core`.

The objective is to activate and leverage what you've already built, not build another system.
