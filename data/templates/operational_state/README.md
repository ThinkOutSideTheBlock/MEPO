# Operational State Reconciliation Input

`operational_snapshot.schema.json` defines the 0.25 snapshot input contract.

The minimum input consists of:

- one current physical-asset record per `asset_id`;
- zero or more listings linked to physical assets;
- zero or more rental records linked to listings and assets;
- zero or more externally observed repair-service cases linked to assets.

Timestamps must include an explicit UTC offset. `state_updated_at` is the timestamp at which the source last verified the asset's operational condition. An optional freshness threshold can make stale serviceable records unavailable pending verification.

Outsourced repair cases are observations, not MEPO-controlled tasks. MEPO records contractor, milestone, and cost evidence but does not choose a contractor, assign technicians, schedule repair work, or execute a purchase order.

Multiple listings may refer to one physical asset. They never create additional physical inventory.
