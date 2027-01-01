# BakaSU compatibility fixes

These patches retain three fixes previously built from Kyura-Ground/BakaSU
when switching to Baka-SU/BakaSU at
`e2a78aaaa089afe856797f5606aef766834a5ef3`. The setup script verifies that
revision and its repository before applying the patches. The revision stays
pinned and the patch files describe the additional changes.

- `fbd4286d24578c958634b3bca1a727e19c0642ca` supplies faultable boot-string
  reads for sleepable inline exec hooks. Extend its manual-hook condition to
  SUSFS, which uses the same syscall context. Tracepoint reads stay nofault.
- `558ca12381c21b4a2086ca86ed01764ba4cc8c68` resolves the fixed daemon path
  with driver credentials and restores the caller before further handling.
- `5c831b88de4964c096f6bcc3e5cac447cf5ee93c` preserves system_server's
  scheduling permission for application processes in the KernelSU domain.

The patches retain their original author, sign-off and Change-Id. They are
applied only to the BakaSU checkout in CI. The existing local KernelSU tree
and uncommitted kernel changes are outside this process.

The argv regression harness runs manual, SUSFS and tracepoint cases in CI.
It and the credential harness compile small test programs and must stay in
CI when local compilation is prohibited.
