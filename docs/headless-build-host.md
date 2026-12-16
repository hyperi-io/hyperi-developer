# Headless build hosts

hyperi-developer also sets up machines with no desktop that run builds and tests for someone working elsewhere: a cloud VM leased per job, a spare server, any box reached only over SSH.

```bash
./install.sh --users builder \
  --tags developer,developer-rust,developer-python,developer-typescript,nodejs,contributor,zram
```

Leave out `developer-gui`, `soe-gui`, `winlike`, `maclike` and `rdp-server`, because nothing renders. `contributor` brings the tools a `hyperi-ci check` run expects. `zram` keeps the [Rust build governor](rust-build-governor.md)'s memory limits throttling a build instead of stalling it.

A cloud image's own account (`ubuntu` on Ubuntu) gets no user-level settings by default ([README](../README.md#which-users-get-the-user-level-settings)). Create the account jobs log in as and name it with `--users`.

Build output, container images and package caches are most of what a build host writes. Put them on a separate volume with one line in `local-config/vars.yml`:

```yaml
developer_cache_root: /cache
```

That moves the docker and containerd roots, the uv cache, sccache, ccache and Rust build output onto the volume. The run stops if nothing is mounted there, so the root filesystem never fills by accident.

## Baking it into an image

When the cache disk exists only at boot (an image built with Packer, say):

1. Mount a tmpfs at the cache root so the mount check passes.
2. Run `install.sh` with `developer_cache_root` set.
3. Record the empty directory tree under the cache root, with owners and modes, then unmount it.
4. At boot, mount the real disk there and restore the tree before containerd and docker start.

The configuration names the same path either way. The image stays small, and the disk can be local NVMe or a network volume.
