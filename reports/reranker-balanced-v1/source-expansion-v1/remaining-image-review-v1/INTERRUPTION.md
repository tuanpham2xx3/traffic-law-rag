# Controlled validator-fix interruption

The main agent stopped its verified worker PID24596 on2026-10-28 after observing
ND151 page1 rejected twice solely because a full-line deletion had an empty
replacement. The legacy validator incorrectly required a trailing newline even
for deleting an entire line. Fixing this does not allow nonempty replacements
to merge with the next source line.

The original checkpoint and receipts remain unchanged. Its RUNNING label is the
last in-process snapshot, not a claim that the process is still alive. Pending
requests retain their reservations; upstream usage is unknown. Recovery must
create a new edition, carry all counters and revalidate source/packet bindings.
Existing valid proposals may be reused with real cache provenance; do not
pretend that model calls or reviews were rerun. No clean/TRAIN admission occurred.
