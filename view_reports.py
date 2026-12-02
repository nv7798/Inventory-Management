import streamlit as st
import pandas as pd

st.set_page_config(page_title="Inventory Reports", page_icon="📊", layout="wide")

st.title("📊 Inventory Reports & Analytics")

if "authenticated" not in st.session_state or not st.session_state.authenticated:
    st.warning("Please log in from the main home page first.")
    st.stop()

st.subheader("Current Stock Overview")

# Placeholder dataframe simulating data fetched from database.py
# Replace this with your actual database fetch function: e.g., df = database.get_all_inventory()
data = {
    "Product ID": [101, 102, 103],
    "Product Name": ["Laptop", "Keyboard", "Monitor"],
    "Category": ["Electronics", "Accessories", "Electronics"],
    "Price (₹)": [45000, 1200, 11000],
    "Stock Quantity": [12, 45, 5]
}
df = pd.DataFrame(data)

# Interactive search filter
search_query = st.text_input("🔍 Search product by name:")
if search_query:
    df = df[df["Product Name"].str.contains(search_query, case=False, na=False)]

st.dataframe(df, use_container_width=True)

# Low stock alert metric example
low_stock_count = len(df[df["Stock Quantity"] < 10])
st.metric(label="Low Stock Items (<10 units)", value=low_stock_count, delta_color="inverse")