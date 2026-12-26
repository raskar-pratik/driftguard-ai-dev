# Data Card — IEEE-CIS Fraud Detection (Kaggle)

- Source: https://www.kaggle.com/competitions/ieee-fraud-detection/data
- License: Subject to Competition Rules (accepted 2026-12-26 by account raskarpratik2026). No redistribution outside Kaggle; competition/personal-research use. Data is Git-ignored (`data/raw/`) and must never be committed/uploaded publicly.
- Downloaded 2026-12-26 (train files only; test files NOT downloaded):
  - train_transaction.csv — 590,540 rows, 394 cols, 683,351,067 bytes, SHA256 3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642
  - train_identity.csv — 144,233 rows, 41 cols, 26,529,680 bytes, SHA256 b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c
- Key fields: TransactionID (join key), isFraud (label), TransactionDT (relative seconds, NOT calendar time).
- Status: acquisition verified. No target-aware EDA, training, or test access yet — chronological split to be frozen before EDA; final test sealed until Week 11; empirical work pending guide/allotment approval.
