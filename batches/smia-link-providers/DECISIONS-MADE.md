# smia-link-providers

- [smia /links providers] chose up/down buttons over drag for the channel reorder — because the spec asks only for a stable stored order and buttons are keyboard-reachable.
- [smia /links providers] chose automatic cache invalidation (the migration purges `links` rows; every channel edit purges `filmot_channels` rows) over a manual deploy step — because a stale URL is the silent failure the operator would not see.
- [smia /links providers] chose one `words-search` page (pagesize 100) plus at most 20 superset entries per forvo lookup over unbounded fan-out — because the free tier is metered and the tail of a substring search is noise.
- [smia /links providers] chose to list forvo's exact matches before its supersets over a flat rate/votes/hits sort — because the design record says exact first and the quality sort still orders within each group.
- [smia /links providers] chose `/filmot-channels` as the endpoint path over `/channels` — because the resource is named for the provider it configures.
