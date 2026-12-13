**Bottom Line:** Absolutely. You can turn your Hetzner C1 server into an organization-level GitHub Actions compute pool, potentially eliminating most of Quantum-L9's billable CI compute minutes while improving execution speed.

GitHub's current billing documentation confirms that **self-hosted runners are free to use.** The proposed $0.002/minute self-hosted runner charge was postponed.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs+1



## **1. Potential savings**

Based on GitHub's standard Linux runner rate of $0.006/minute:&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Docs



Monthly billable CI minutes

# **200,000**

Offloaded to Hetzner

**90%**

Current compute cost

# **$1,200/mo**

Remaining GitHub cost

# **$120/mo**

Current

After migration

Annual gross compute savings

# **$12,960**

Illustrative estimate. Excludes additional Hetzner capacity, storage charges and runner maintenance.

## **2. How I would implement it for L9**

**Quantum-L9 repositories**

PRs · pushes · nightly workflows

**GitHub Actions**

Scheduling · orchestration · check results

### **l9-ci-core**

Centralized runner routing policy

**Hetzner C1**

Primary compute

Runner 1

Runner 2

Runner 3

Runner 4

**GitHub hosted**

Secondary computeUntrusted jobs and overflow

Proposed topology. Four runner slots illustrated, not capacity-verified.

GitHub continues managing workflows, PR checks, logs, scheduling and merge gates. Hetzner supplies the muscle.

No need to replace GitHub Actions or rebuild your CI machinery.

## **3. What to migrate**

| Workload                    | Target              | Priority            |
| --------------------------- | ------------------- | ------------------- |
| Nightly comprehensive tests | C1                  | Immediate           |
| Integration tests           | C1                  | Immediate           |
| Semgrep and security scans  | C1                  | Immediate           |
| Dependency analysis         | C1                  | Immediate           |
| Conformance testing         | C1                  | High                |
| Compiler qualification      | C1                  | High                |
| Docker builds               | C1                  | High                |
| Trusted PR validation       | Isolated C1 runners | After qualification |
| Untrusted PR execution      | GitHub hosted       | Retain              |

## **4. Additional performance gains**

Beyond saving minutes, self-hosting enables:

- **Persistent dependency caches:** Python, npm, Docker layers and toolchains, with appropriate isolation.
- **Prebuilt execution images:** Eliminate repeated environment provisioning.
- **More powerful hardware:** Potentially faster tests than standard GitHub two-core runners.
- **Controlled concurrency:** Allocate compute between daytime PR validation and nightly qualification.
- **Local artifact reuse:** Reduce repeated downloads and builds.

## **5. Where this belongs in L9**

I would assign this to the existing CI constellation CTO.

| Repository              | Proposed responsibility                                    |
| ----------------------- | ---------------------------------------------------------- |
| `l9-ci-core`            | Central runner selection and execution policy              |
| `l9-ci-sdk`             | Consumer compatibility, if needed                          |
| `l9-repo-template`      | Propagation through existing shared workflows              |
| `l9-observability-core` | Compute utilization, queue latency and savings measurement |

These are proposed placements pending inspection of current implementations.

**Do not individually retrofit 60+ repositories.** Leverage the centralized CI machinery you already built.

## **Devil's Advocate**

C1 also hosts your Graphiti Memory infrastructure. Running arbitrary CI code directly on that host introduces security and resource contention risks.

Use isolated, preferably ephemeral VM-based runners, enforce resource limits, and prevent access to production credentials and services. GitHub itself recommends caution with persistent self-hosted runners, even for private repositories.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.github.com\&sz=32)

GitHub Enterprise Cloud Docs



If C1 lacks spare capacity, a dedicated Hetzner CI server may be substantially cheaper than continuing to purchase GitHub compute minutes.

## **Next Highest Leverage Move**

Have the CI CTO inspect:

- C1 available CPU, RAM, disk and utilization.
- Existing self-hosted runner support across the CI constellation.
- Actual GitHub Actions billable minutes by workflow.
- The smallest centralized change necessary to route trusted workloads to Hetzner.

**I would prioritize this for immediate activation alongside CI deduplication.** Deduplication eliminates unnecessary compute; self-hosting reduces the cost of necessary compute. Together, they attack both sides of your problem.
