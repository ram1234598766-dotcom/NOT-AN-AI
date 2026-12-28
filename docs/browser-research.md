# Experimental Chrome research

Install Playwright with `python -m pip install playwright` and install Google Chrome separately.

Search only:

```bash
python browser_research.py "your question" --limit 3
```

Optional third-party page visits:

```bash
python browser_research.py "your question" --limit 3 --read-pages
```

Search sends the question to Google. Page visits contact third-party sites and may disclose your IP address. Do not submit private information. Google may restrict automated searches; stop when challenged. This module is experimental, not connected to the chat server, and must not be exposed as a public endpoint. Public-address checks are not a complete DNS rebinding defense. Results are extractive excerpts, not verified answers.\n\nStructured research output also includes cautious material-type hints such as research-publication candidate, review/synthesis candidate, dataset/record candidate, or news/commentary candidate. These are inferred from visible titles, URL paths, hostnames, and excerpt wording; they do not verify that a work is original research, peer reviewed, independent, authoritative, or accurate. An unclear label is retained when there is not enough visible evidence.
