# Draft Multi-System Johnny.Decimal Specifications

This directory contains draft Johnny.Decimal system definitions adhering to the unified JDexer / Whisker specification format.

## Draft Index

| File | Duplicate / Alias | System ID | Entity Name | Business Domain | Device Prefix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `schema-k11.yaml` | `k11-schema-draft.yaml` | `K11` | Klik-A-Snap Photography Services | Commercial photography, studio operations, SnapID school cards, media production | `K11.21` |
| `schema-r41.yaml` | `r41-schema-draft.yaml` | `R41` | Raizen Systems | Bespoke software systems for SMEs, homelab/cloud infrastructure, IT consulting | `R41.21` |

## Enforced Standards

1. **3-Digit Padded Device Keys**: Every device identifier in `devices` is normalized and quoted as a 3-digit string (e.g., `'015'`, `'030'`, `'200'`, `'204'`, `'212'`).
2. **Inclusive-OR Device Paths**: Device `paths` mappings conform strictly to the inclusive-OR rule (`storage_present OR index_present`). Both paths together are valid; either path alone is valid; omission of both is invalid.
3. **Canonical Data Buckets**: Data buckets map strictly to backup tiers A through E using canonical identifiers (`identity_critical`, `work_irreplaceable`, `media_irreplaceable`, `media_library`, `media_downloads`, `downloads`, `media_ephemeral`, `disposable`).
4. **Standardized Hierarchy Layout**: Area and category structures preserve Johnny.Decimal standards (00-09 System management, 10-19 Business administration, 20-29 Products/suppliers/equipment/processes/inventory, 30-39 Marketing/channels/customers/orders/shipping, 40-49 Codebases/Software, 80-89 Creative inputs library, 90-99 Creative outputs portfolio).
5. **Absolute No-Word-Wrapping**: All specification files, documents, and schema lines adhere to the workspace-wide unbroken line policy.
