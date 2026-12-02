# Three-model download tool

`fetch_models.py` uses only Python's standard library. Run it from this package on the cloud host. It does not install software or start inference. No argument displays help.

```bash
python fetch_models.py
python fetch_models.py plan
python fetch_models.py verify
```

The default model root is `/mnt/workspace/kage-h3-cloud/ComfyUI/models`. Each command accepts `--root /your/ComfyUI/models`.

`plan` only inspects local filenames, sizes and partial provenance; a complete-sized file is reported as `present_unverified`. `verify` reads the complete SHA256 of every final file and returns failure if any is missing, different or unverified. Neither command connects to the network, creates directories or promotes partial files.

To download, first confirm the **remaining personal storage quota** in the cloud service console. Filesystem/NAS `df` capacity is not the personal quota. Download requires the total bytes still missing plus a fixed **6 GiB reserve**. With no files present, this is approximately **19.788 GiB**. The reserve is a minimum for this operation; it does not certify that every future output or dependency will fit.

```bash
# Replace 25 with the actual remaining personal quota you have just confirmed.
python fetch_models.py download --quota-free-gib 25
```

Only the three `cached_F_required` entries from `../migration-manifest.json` are in `models.json`: Turbo Q4, video VAE, audio VAE, totalling 14,804,548,536 bytes. Paths in `models.json` are relative to the model root and omit the leading `models/`. The audio URL uses upstream `main`, with its expected SHA256 fixed; an upstream content change is rejected.

Downloads are sequential, with one request per missing model and no automatic retry. Existing files are fully hashed and skipped only when valid. A different existing final file is never overwritten. Resume uses `.part` plus matching `.part.json` provenance; an unknown or mismatched partial stops the operation. A resumed response must be HTTP 206 with exact start, end, total and remaining Content-Length. Ignored ranges, HTML, unexpected redirects, short/long bodies and wrong hashes fail without publishing an invalid model. Successful publication uses an atomic no-overwrite hard link. If the filesystem does not support this operation, the verified partial remains and the tool stops; it does not silently copy over an existing file.

Only public HTTPS Hugging Face and explicitly reviewed official CDN hosts are allowed. The tool does not read tokens, proxy credentials or mirror configuration. A future new CDN hostname requires code review instead of allowing arbitrary redirects. No private media is uploaded.

An interrupted download keeps its partial data for a later explicit `download` command. A process killed before cleanup can leave `.fetch-models.lock`; inspect the recorded PID and process before manually removing a stale lock. Do not launch multiple downloaders against one model root.

CPU verification uses tiny temporary files and mock HTTP responses, with no sockets, model download or GPU:

```bash
python -B -m unittest -v test_fetch_models
```
