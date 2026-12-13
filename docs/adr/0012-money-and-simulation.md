# ADR-0012 VND comparison and simulated procurement

Accepted for the WP02 offer comparison. WP07 owns order snapshots and allocation policy. Invoice and receiving scenarios remain pending.

Core stores VND as checked integer amounts and emits decimal strings. Offers must identify the exact active SKU revision and canonical order pack. For a positive pack quantity, subtract the fixed line discount from the extended net amount. Compute tax using integer basis points, adding 5,000 before division by 10,000 to round half up. Add known shipping once per allocation. Reject overflow. Unknown shipping produces a null comparable total. Unknown availability requires confirmation and cannot drive an automatic allocation.

The comparison checks dates, active supplier, warehouse, minimum order, available packs and expected revisions. It orders known totals before unknown totals and uses the offer UUID for deterministic ties. The bounded split search returns a feasible allocation when available. Its cost order does not guarantee a global optimum. Results are previews. They send no orders or payments. Future purchasing must revalidate all references before acting on them.
