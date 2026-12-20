# Knowledge collection and external dependencies

The frozen passages are curated paraphrases with original source URLs, passage IDs, keywords and provenance, in `part2/knowledge/passages.json`. No embedding model, hosted judge or proprietary live model. TF-IDF uses unigrams/bigrams and cosine similarity. Consult each source for its own terms and preserve author/source attribution.

| Passage ID | Source |
|---|---|
| K-BRUTE-1 | [MITRE ATT&CK T1110: Brute Force](https://attack.mitre.org/techniques/T1110/) |
| K-PROBE-1 | [MITRE ATT&CK T1046: Network Service Discovery](https://attack.mitre.org/techniques/T1046/) |
| K-DOS-1 | [MITRE ATT&CK T1498: Network Denial of Service](https://attack.mitre.org/techniques/T1498/) |
| K-DOS-2 | [MITRE ATT&CK T1498.001: Direct Network Flood](https://attack.mitre.org/techniques/T1498/001/) |
| K-WEB-1 | [OWASP: SQL Injection](https://community.owasp.org/attacks/SQL_Injection) |
| K-WEB-2 | [OWASP: Cross Site Scripting](https://community.owasp.org/attacks/xss/) |
| K-CONN-1 | [Zeek connection record (v6.2.1)](https://docs.zeek.org/en/v6.2.1/scripts/base/protocols/conn/main.zeek.html) |
| K-FTP-1 | [RFC 959: File Transfer Protocol, section 4.1.1](https://www.rfc-editor.org/rfc/rfc959.html) |

## Third-party dependencies
All pinned versions matched the installed interpreter; see dependency_metadata.json for exact installed package metadata, including declared licence/classifier and licence-file names. This is an inventory, not a legal clearance or proof of licence of every transitive file. Packages are installed, not vendored; their licences remain applicable.

| Package | Version | Declared licence expression or classifier |
|---|---|---|
| charset-normalizer | 3.5.3 | MIT |
| cloudpickle | 3.1.3 | BSD-3-Clause |
| contourpy | 1.4.0 | BSD-3-Clause |
| cycler | 0.12.1 | License :: OSI Approved :: BSD License |
| flatbuffers | 26.12.11 | Apache 2.0 |
| fonttools | 4.69.1 | MIT |
| joblib | 1.6.0 | BSD-3-Clause |
| kiwisolver | 1.5.1 | License :: OSI Approved :: BSD License |
| matplotlib | 3.11.2 | License :: OSI Approved :: Python Software Foundation License |
| narwhals | 2.31.0 | MIT |
| networkx | 3.7 | BSD-3-Clause |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| onnxruntime | 1.32.0 | License :: OSI Approved :: MIT License |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pandas | 3.1.2 | BSD-3-Clause |
| pillow | 13.0.0 | MIT-CMU |
| protobuf | 7.37.0 | BSD-3-Clause |
| psutil | 7.2.2 | BSD-3-Clause |
| pymupdf | 2.2 | Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License |
| pymupdf4llm | 2.2 | not declared in installed metadata; refer upstream |
| pymupdf_layout | 2.2 | not declared in installed metadata; refer upstream |
| pyparsing | 3.3.4 | MIT |
| pypdf | 7.4.1 | BSD-3-Clause |
| python-dateutil | 4.0.0 | BSD-3-Clause |
| PyYAML | 6.0.5 | License :: OSI Approved :: MIT License |
| reportlab | 5.1.3 | License :: OSI Approved :: BSD License |
| scikit-learn | 1.10.0 | BSD-3-Clause |
| scipy | 1.18.1 | License :: OSI Approved :: BSD License |
| shap | 0.54.1 | License :: OSI Approved :: MIT License |
| slicer | 0.0.8 | License :: OSI Approved :: MIT License |
| tabulate | 0.10.0 | MIT |
| threadpoolctl | 3.8.0 | BSD-3-Clause |
| tqdm | 4.70.2 | MPL-2.0 AND MIT |
| truststore | 0.10.5 | MIT |
| tzdata | 2026.6 | Apache-2.0 |

Qwen3-4B-Instruct-2507 Apache 2.0: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/main/LICENSE. Ollama distribution: https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M. Ollama and Tectonic are installed independently and not copied to the public repository. No project code licence chosen by assistant.
