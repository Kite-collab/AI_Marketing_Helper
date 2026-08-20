import requests
import json
import os

# Import our query generator
from query_generator import generate_queries


# --------------------------------------------------
# 1. SearXNG API address
# --------------------------------------------------

SEARXNG_URL = "http://localhost:8080/search"


# --------------------------------------------------
# 2. Business information
# --------------------------------------------------

business_name = "ABC Cafe"
industry = "cafe"
location = "Pune"
target_customer = "college students"


# --------------------------------------------------
# 3. Generate search queries
# --------------------------------------------------

queries = generate_queries(
    business_name,
    industry,
    location,
    target_customer
)

print("Generated Queries:")
print("------------------")

for i, query in enumerate(queries, start=1):
    print(f"{i}. {query}")


# --------------------------------------------------
# 4. Search every query using SearXNG
# --------------------------------------------------

all_results = []

for query in queries:

    print(f"\nSearching: {query}")

    params = {
        "q": query,
        "format": "json"
    }

    response = requests.get(SEARXNG_URL, params=params)

    print("Status Code:", response.status_code)

    # Check if request was successful
    if response.status_code != 200:
        print("Search failed for:", query)
        continue

    data = response.json()

    print("Results found:", len(data["results"]))


    # --------------------------------------------------
    # 5. Extract useful information
    # --------------------------------------------------

    for result in data["results"]:

        all_results.append({
            "search_query": query,
            "title": result.get("title"),
            "url": result.get("url"),
            "content": result.get("content"),
            "engine": result.get("engine")
        })


# --------------------------------------------------
# 6. Save ALL results
# --------------------------------------------------

file_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "search_results.json"
)

with open(file_path, "w", encoding="utf-8") as file:

    json.dump(
        all_results,
        file,
        indent=4,
        ensure_ascii=False
    )

# --------------------------------------------------
# 7. Final summary
# --------------------------------------------------

print("\n======================================")
print("Source discovery completed!")
print("Total queries:", len(queries))
print("Total results collected:", len(all_results))
print("Saved to: search_results.json")
print("======================================")