# Architecture design documents

- [SG-04A System Architecture and Technical Design](SG-04A-system-architecture.md): system context, components, lifecycle, persistence, traceability, evidence/verdict policy, frontend, security and implementation sequence.
- [SG-04A logical data model](SG-04A-data-model.md): entities, relationships, integrity and artifact lifecycle.
- [SG-04A API contracts](SG-04A-api-contracts.md): proposed versioned resources, validation, state transitions, examples and safe error semantics.
- [SG-04A security design](SG-04A-security-design.md): assets, boundaries, threats, controls and failure handling.
- [SG-04A architecture traceability matrix](SG-04A-architecture-traceability.csv): 68 criterion rows covering 54 requirements, design sections, existing test-plan cases, related open gates and validation status.
- [SG-04A mandatory-condition disposition](SG-04A-condition-matrix.md): proposed decisions, required proofs, role owners and closure gates for all 12 still-open conditions.
- [SG-04A deliverables register](SG-04A-deliverables.md): delivered documents, diagrams, ADR boundaries, proof gates and implementation plan.

SG-04D remediation contracts are recorded in §17 of the system architecture and in the SG-04D additions to the data model, API and security documents. The [SG-04D closure report](../../codex-evidence/design/SG-04D-closure.md) reconciles SG-04C findings, requirement traceability, all 12 OPEN gates, feasibility limitations and product-owner decisions. SG-04R authorizes the prospective lifecycle policy; the architecture and technology recommendations remain reviewable proposals, and no gate closure or capability activation is implied.

These are Design documents submitted for product-owner approval. Their presence does not close M3 conditions or authorize M4 implementation.

The supplementary GitHub Insights view uses a dedicated metadata adapter and static Hosted Demo fixture. Its request and cache paths are independent of the audit store. [SG-GH-01 integration boundary](../adr/SG-GH-01-github-insights.md)

The current BUILD inventory records the implemented local journey, the missing production runner and guest adapter boundary, the offline and external verification gaps, and the approved later P1/P2 sequence. [G12 implementation assessment](../../codex-evidence/implement/SG-05I-G12.md) · [Criterion-level inventory](../../codex-evidence/implement/SG-05I-G12-reconciliation.csv)
