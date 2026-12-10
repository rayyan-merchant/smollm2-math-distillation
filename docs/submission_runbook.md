# Setup and reproduction

Install the package with `python -m pip install -e ".[demo,dev,plots]"`.
Start `python -m streamlit run app/app.py --server.address 127.0.0.1`.

Restore the private approved model directories described in the README.
The demo requires the frozen model and pinned tokenizer. Use the optional
semantic judge only after providing OPENAI_API_KEY through the server's
environment or ignored .env file.

The CPU demo uses float32. The frozen research runtime and tag requirements
are documented in the README and frozen configuration. Both freeze tags and
their historical evidence remain in Git. Protected evaluation and training
commands retain their executable approval guards. Internal development records
are available in the local archive or original Git history.

For public aggregate reproduction, verify the committed result JSON and CSV
files against the displayed README numbers:

```sh
python scripts/check_report_numbers.py README.md
python -m pytest -q
python -m ruff check src tests app scripts
python -m build --wheel
```

A clean clone intentionally has no weights, private datasets, raw predictions,
review sheets or credentials. Unit tests use synthetic inputs. Some integration
tests require extra dependencies; inspect skip reasons. No benchmark execution
is needed to check the public package.

Independent human error labels and the author-approved university report are
remaining submission deliverables. Source licensing requires the authors'
explicit selection. Third-party notices stay with their metadata.
