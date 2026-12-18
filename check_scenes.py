from pystac_client import Client
import planetary_computer as pc
import config as C

cat = Client.open(C.STAC, modifier=pc.sign_inplace)
items = list(cat.search(
    collections=["sentinel-2-l2a"], bbox=C.BBOX, datetime=C.DATES,
    query={"eo:cloud_cover": {"lt": C.MAX_CLOUD}}).items())

print(len(items), "scenes mile")
for i in sorted(items, key=lambda x: x.datetime):
    print(i.datetime.date(), "cloud=%.1f%%" % i.properties["eo:cloud_cover"], i.id)

wc = list(cat.search(collections=["esa-worldcover"], bbox=C.BBOX).items())
print("WorldCover items:", len(wc))
