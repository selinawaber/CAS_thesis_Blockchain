import pandas as pd
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
FILENAME = DATA_DIR / "trades0.parquet"
OUTPUT_FILENAME = DATA_DIR / "Reduced_trades0.parquet"

# Load trades (recommended for most users)
df = pd.read_parquet(FILENAME)
print(f"Total trades: {len(df):,}")

new_df = df.head(100000)

new_df.to_parquet(OUTPUT_FILENAME)
