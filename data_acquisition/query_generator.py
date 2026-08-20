def generate_queries(business_name, industry, location, target_customer):
    queries = [
        f"{business_name} competitors {location}",
        f"{industry} competitors {location}",
        f"best {industry} businesses {location}",
        f"affordable {industry} {location}",
        f"{industry} for {target_customer} {location}",
        f"{business_name} reviews",
        f"{business_name} alternatives",
        f"{industry} customer reviews {location}",
    ]

    return queries


# Test business
business_name = "ABC Cafe"
industry = "cafe"
location = "Pune"
target_customer = "college students"

queries = generate_queries(
    business_name,
    industry,
    location,
    target_customer
)

print("Generated Search Queries:")
print("-------------------------")

for i, query in enumerate(queries, start=1):
    print(f"{i}. {query}")