import pandas as pd

df = pd.read_csv("dataset.csv/Sample - Superstore.csv")

print(df.head())
print(df.info())
print(df.describe())