
from live_inventory import get_live_inventory

inventory = get_live_inventory()

print("\nTOTAL RECORDS:", len(inventory))
print("\nMEDICINE DETAILS:")

for item in inventory:
    print(item)
