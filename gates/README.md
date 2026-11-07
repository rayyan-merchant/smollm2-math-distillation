# gates/

`gates.yaml` defines the gates (title, signers, prerequisite tasks, optional git tag). `state/<GATE>.yaml` records signatures, written by `scripts/coord/gate.py`.
A gate passes when all signers signed and its tag exists. Tags lock artifacts: after the tag, the locked files are read-only.
```
gate.py status
gate.py sign GATE_B     # signer's human, after personally checking
gate.py tag GATE_B      # then: git push origin splits-locked
```
