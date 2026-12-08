import json
import xgboost as xgb

# Load trained model
model = xgb.XGBRegressor()
model.load_model("xgboost_demand_model.json")

# Load feature information
with open("feature_info.json", "r") as file:
    feature_info = json.load(file)

features = feature_info["feature_columns"]
medicine_ids = feature_info["medicine_ids"]

print("=" * 45)
print("PHARMAPULSE AI - MODEL VERIFICATION")
print("=" * 45)

print("\nModel loaded successfully!")
print("Model input features:", model.n_features_in_)
print("Saved feature count:", len(features))

print("\nFEATURES:")
for feature in features:
    print("-", feature)

print("\nMEDICINE IDs:")
print(medicine_ids)

print("\nVerification completed!")