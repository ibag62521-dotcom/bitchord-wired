# Source and build information / 소스 및 빌드 정보

Modified versions dated 2026-12-20. This independent modification retains the upstream GPLv3 license, copyright notices and applicable dependency licenses. No claim of upstream endorsement is made. See [LICENSE](LICENSE).

The tested installers are derived from these exact inputs. Release source archives contain tracked source files, local modifications and build scripts. Public configuration examples and third-party license notices remain with the source. Production signing keys and personal VPN configuration are not distributed. Users can build and sign their own APK with their own key.

| Component | Exact revision |
| --- | --- |
| Android upstream | [99f43f42](https://github.com/kushagrasinghx/BitChord/tree/99f43f42ae37dedf3f5f021b1ede437662198f7b) |
| Android modifications | [2b45c3eb](https://github.com/ibag62521-dotcom/bitchord-wired/tree/2b45c3eb13438400f60fa3191a7782304e09b98f) |
| PC upstream | [d752d3f5](https://github.com/TeamBitChord/BitChord-PC/tree/d752d3f5bfef76a476291ada957e6168519cdcdf) |
| PC modifications | [dcee59ee](https://github.com/ibag62521-dotcom/bitchord-wired/tree/dcee59eec92511a3375509911463487f8def4060) |
| WireGuard integration | [d03b7439](https://github.com/seo-rii/morphe-patches/tree/d03b7439f517eeed13d12edc1f922ee0e640cd13) |

Android: the [build workflow](https://github.com/ibag62521-dotcom/bitchord-wired/blob/2b45c3eb13438400f60fa3191a7782304e09b98f/.github/workflows/link-conf.yml) checks out the original source, builds the native tunnel, applies Link's Python integration script and runs Gradle. The [tested run](https://github.com/ibag62521-dotcom/bitchord-wired/actions/runs/50503622121) used the permanent Link signing certificate.

Windows: the [build workflow](https://github.com/ibag62521-dotcom/bitchord-wired/blob/dcee59eec92511a3375509911463487f8def4060/.github/workflows/link-pc.yml) builds the native tunnel and applies the Link JavaScript changes to the original PC 1.11 installer (verified by SHA256), then packages with NSIS. The [tested run](https://github.com/ibag62521-dotcom/bitchord-wired/actions/runs/50589326984) passed installation and settings tests. This is a binary-patching build using the pinned upstream package as an input. A clean build of the modified desktop application directly from upstream TypeScript/React source has not yet been verified; the actual patch and build scripts and upstream source are provided for inspection. No bit-for-bit reproducibility claim is made.

For historical releases, use the source archive associated with the release tag and its build workflow. If a source dependency, notice or file is missing, please report it to this fork for correction before further redistribution.
