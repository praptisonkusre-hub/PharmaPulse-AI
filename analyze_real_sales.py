
import pandas as pd

# Load SQL Server sales data
df = pd.read_csv("real_pharmacy_sales.csv")

df["date"] = pd.to_datetime(df["date"])

print("=" * 45)
print("REAL SALES DATA ANALYSIS")
print("=" * 45)

print("\n1. Total Records:", len(df))

print("2. Unique Medicines:", df["medicine_id"].nunique())

print("3. Total Quantity Sold:", df["quantity_sold"].sum())

print("4. First Sale Date:", df["date"].min())

print("5. Latest Sale Date:", df["date"].max())

print("\n6. Missing Values:")
print(df.isnull().sum())

print("\n7. Duplicate Records:")
print(df.duplicated(
    subset=["date", "medicine_id"]
).sum())

print("\n8. Medicine-wise Sales:")
print(
    df.groupby("medicine_id")["quantity_sold"]
    .sum()
    .sort_values(ascending=False)
)

print("\n9. Sales Dataset Preview:")
print(df.head(10).to_string(index=False))
