# Commands for You to Run Locally in Your (env)
```DOS

python --version
pip install -e ./packages/onecare-licensing
python -c "import onecare_licensing; from onecare_licensing import generate_ed25519_keypair, sign_license_payload, verify_license_token; print('Phase 1 imports OK')"
pytest packages/onecare-licensing/tests/test_crypto_and_policy.py
```