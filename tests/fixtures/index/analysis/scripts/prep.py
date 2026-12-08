import pandas as pd

counts = pd.read_csv("data/counts.csv")
counts.to_parquet("data/counts.parquet")
