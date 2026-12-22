# Source and build information / 소스 및 빌드 정보

Modified versions dated 2026-12-22. This independent modification retains the upstream GPLv3 license, copyright notices and applicable dependency licenses. No claim of upstream endorsement is made. See [LICENSE](LICENSE).

The installers are derived from these exact inputs. Release source archives contain tracked source files, local modifications and build scripts. Public configuration examples and third-party license notices remain with the source. Production signing keys and personal VPN configuration are not distributed. Users can build and sign their own APK with their own key.

| Component | Exact revision |
| --- | --- |
| Android upstream | [99f43f42](https://github.com/kushagrasinghx/BitChord/tree/99f43f42ae37dedf3f5f021b1ede437662198f7b) |
| Android modifications | [f2305044](https://github.com/ibag62521-dotcom/bitchord-wired/tree/f23050449fb9402e36a9e44dfdd1ac48c687f2b6) |
| PC upstream | [d752d3f5](https://github.com/TeamBitChord/BitChord-PC/tree/d752d3f5bfef76a476291ada957e6168519cdcdf) |
| PC modifications | [fdc097b6](https://github.com/ibag62521-dotcom/bitchord-wired/tree/fdc097b65d9c9c8d474b8dcb5ec6992c91cb74ed) |
| WireGuard integration | [d03b7439](https://github.com/seo-rii/morphe-patches/tree/d03b7439f517eeed13d12edc1f922ee0e640cd13) |

Android: the [build workflow](https://github.com/ibag62521-dotcom/bitchord-wired/blob/f23050449fb9402e36a9e44dfdd1ac48c687f2b6/.github/workflows/link-conf.yml) checks out the original source, builds the native tunnel, applies Link's Python integration script and runs Gradle. The [tested run](https://github.com/ibag62521-dotcom/bitchord-wired/actions/runs/51038933532) used the permanent Link signing certificate.

Windows: the [build workflow](https://github.com/ibag62521-dotcom/bitchord-wired/blob/fdc097b65d9c9c8d474b8dcb5ec6992c91cb74ed/.github/workflows/link-pc.yml) builds the native tunnel and applies the Link JavaScript changes to the original PC 1.11 installer (verified by SHA256), then packages with NSIS. The [tested run](https://github.com/ibag62521-dotcom/bitchord-wired/actions/runs/50808834768) passed installation and settings tests. This is a binary-patching build using the pinned upstream package as an input. A clean build of the modified desktop application directly from upstream TypeScript/React source has not yet been verified; the actual patch and build scripts and upstream source are provided for inspection. No bit-for-bit reproducibility claim is made.

Windows MultiServer 1.11.0.5 uses the [previous Windows installer](https://github.com/ibag62521-dotcom/bitchord-wired/releases/download/link-2026.12.22/BitChord-Link-Windows-x64.exe) from that tested build as input. Unpack source-windows-multi.tar.gz. On Linux x64 with Node 24, npm, 7z, git, curl, dpkg-deb and Python 3, run `bash windows-multi/package.sh BitChord-Link-Windows-x64.exe MultiServer.exe`. The script verifies the input, applies the included renderer and main-process changes, checks the ASAR, and repackages with NSIS. The Windows execution tests above apply to the base build only.

For historical releases, use the source archive associated with the release tag and its build workflow. If a source dependency, notice or file is missing, please report it to this fork for correction before further redistribution.
