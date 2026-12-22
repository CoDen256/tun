"""
archive/ — the yearly archives (design K14).

THE SECOND OF THE TWO BACKUPS, and the one that carries the bulk. The daily
git backup holds the `kvern` database without its rebuildable tables; this
holds what the database deliberately does not — every subtitle file exactly
as NRK served it, its stored track list, and enough catalogue to put those
programmes back on a library shelf.

Between them, "an empty kvern can be brought back without a single request to
NRK" is true, which is the whole purpose of `specs/kvern-archive`.

ONE WRITER. `kvern-crawler` is the only process that writes to the
`kvern_data` volume (K2), so it is the only process that runs `run_backup`.
The UI asks by setting `Setting.backup_requested_at`; it never writes an
archive itself.
"""
