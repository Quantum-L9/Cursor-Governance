**This is the central gap in Website-Bot today.** I went directly into the source code rather than relying on the architectural descriptions.

Website-Bot currently has a deterministic website code assembler and compiler. It does not yet have a demonstrated autonomous frontend software engineer that authors original website source code.

Those are substantially different capabilities.

## **1. What actually produces the website code today?**

| Component                                                                                                                                        | Actual responsibility                                                                                      |
| ------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| [`DesignIntelligenceStage.ts`](https://github.com/Quantum-L9/Website-Bot/blob/main/src/stages/DesignIntelligenceStage.ts?utm_source=chatgpt.com) | Determines design tokens and layout preferences.                                                           |
| [`SectionRegistry`](https://github.com/Quantum-L9/Website-Bot/blob/main/astro_template/src/components/SectionRegistry.ts?utm_source=chatgpt.com) | Provides predefined component types and layout variants.                                                   |
| [`astro_template/`](https://github.com/Quantum-L9/Website-Bot/tree/main/astro_template?utm_source=chatgpt.com)                                   | Contains previously authored frontend source code.                                                         |
| [`SiteAssemblerStage.ts`](https://github.com/Quantum-L9/Website-Bot/blob/main/src/stages/SiteAssemblerStage.ts?utm_source=chatgpt.com)           | Materializes the customer-specific Astro project using templates, content, assets and route definitions.   |
| [`SiteBuildStage.ts`](https://github.com/Quantum-L9/Website-Bot/blob/main/src/stages/SiteBuildStage.ts?utm_source=chatgpt.com)                   | Installs dependencies, runs Astro checks, compiles the project and records the resulting artifact digests. |

I've verified the assembler, design intelligence and build-stage implementations.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2



The assembler does physically write source files. But its creative possibilities are constrained by code and component choices already programmed into the factory.

## **2. Here is the actual smoking gun**

In `SiteAssemblerStage.ts`, the `writeProject()` method copies the existing Astro template into the customer's project directory.

The `writeRedesignPages()` method then constructs each page using a predetermined source-code template.

Its essential behavior, simplified from the actual implementation, is:

```
<BaseLayout>
  {sections.map(section =>
    <SectionRenderer
      name={section.name}
      content={section.content}
      layout={section.layout}
    />
  )}
</BaseLayout>
```

Every customer page is essentially a composition of registered sections. The AI supplies the data; the factory supplies the implementation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+1



The design intelligence model's response is even more constrained. Its prompt requests a JSON object containing colors and fonts, rather than frontend code.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



## **3. What exists versus what is planned**

### **Current implementation**

Business specification + research

**AI intelligence**

Content, colors, fonts, section selection

**Deterministic template assembly**

Prewritten Astro components

Astro compiler → Customer website

### **Accepted future architecture — ADR-0023**

Business specification + research

**PresentationGenerationStage**

Planned

AI authors original Astro, CSS, SVG and JavaScript

Trusted shell

Security, SEO, forms

Generated body

Original presentation

Sandboxed build + validation

Customer website

The architecture you approved yesterday in [ADR-0023](https://github.com/Quantum-L9/Website-Bot/blob/main/docs/adr/ADR-0023-generated-presentation-in-trusted-shell.md?utm_source=chatgpt.com) specifically addresses this deficiency.

However, the actual code-generation capability is scheduled for **Creative PR 2**, with these proposed implementation files:

- `src/presentation/generate.ts`
- `src/presentation/prompt.ts`
- `src/presentation/props.ts`
- `src/presentation/record.ts`
- `src/stages/PresentationGenerationStage.ts`

PR #406, currently open, establishes the sandbox and trusted shell. It does not itself introduce the intelligence that writes original website code.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+2



## **4. But there is a deeper architectural question**

Reading the proposed implementation plan, I'm concerned that we may be replacing a deterministic template generator with a **single-pass probabilistic code generator**, rather than building a competent autonomous website developer.

The plan budgets one model call for site-wide visual language and one composition call per route, with limited repair.

Consider what a competent coding agent does when you ask it to build an exceptional website:

| Capability                       | Simple code generation   | Autonomous coding agent                        |
| -------------------------------- | ------------------------ | ---------------------------------------------- |
| Writes original source           | Yes                      | Yes                                            |
| Understands existing codebase    | Limited supplied context | Actively investigates                          |
| Builds and renders               | External pipeline        | Uses results to inform decisions               |
| Inspects its own visual output   | Not inherently           | Yes                                            |
| Diagnoses poor design            | Not inherently           | Yes                                            |
| Revises individual files         | Limited repair           | Iteratively                                    |
| Optimizes performance            | Initial instructions     | Measures and improves                          |
| Preserves working functionality  | Contract enforcement     | Contract enforcement plus contextual reasoning |
| Determines when work is finished | Pipeline completion      | Evidence-based acceptance                      |

The current plan certainly moves toward original code generation. But generating source code and engineering a high-quality software product are not synonymous.

## **5. The L9 leverage opportunity**

L9 already invests heavily in coding intelligence, governed execution, cognitive alignment, architectural review and iterative remediation.

**Why would Website-Bot reinvent a weaker version of those capabilities through a handful of direct LLM calls?**

I would investigate whether Website-Bot should own the website-specific mission, requirements, acceptance criteria and release lifecycle, while consuming a reusable, governed coding capability that actually authors and iteratively improves the customer website.

That does not necessarily require a new Dependency. We first need to establish what existing L9 capabilities can fulfill this role.

This is potentially a much more consequential architectural exploration than tuning the creative acceptance thresholds.

**Verification boundary:** I inspected the available assembler, design and build source, ADR-0023, the creative implementation plan and current open PRs. I have not executed the pipeline or completed an exhaustive repository census. The specialized evidence-review skill was unavailable. My concern about single-pass generation is an architectural assessment of the documented plan, not a claim about an implemented PR 2.
