import streamlit as st

st.set_page_config(page_title="Manage Inventory", page_icon="📝", layout="wide")

st.title("📝 Manage Inventory & Products")

# Check if user is logged in
if "authenticated" not in st.session_state or not st.session_state.authenticated:
    st.warning("Please log in from the main home page first.")
    st.stop()

tab1, tab2 = st.tabs(["➕ Add New Product", "🔄 Update Stock / Delete"])

# --- TAB 1: ADD PRODUCT ---
with tab1:
    st.subheader("Add a New Product to Catalog")
    
    with st.form("add_product_form"):
        name = st.text_input("Product Name")
        category = st.text_input("Category")
        price = st.number_input("Price (₹)", min_value=0.0, format="%.2f")
        quantity = st.number_input("Initial Quantity", min_value=0, step=1)
        
        submit_product = st.form_submit_button("Save Product")
        
        if submit_product:
            if name.strip() == "":
                st.error("Product name cannot be empty.")
            else:
                # TODO: Replace this comment with your actual backend function call
                # e.g., from product import add_product; add_product(name, category, price, quantity)
                st.success(f"Product '{name}' added successfully!")

# --- TAB 2: UPDATE STOCK ---
with tab2:
    st.subheader("Update Stock Quantity")
    
    with st.form("update_stock_form"):
        prod_id = st.number_input("Product ID", min_value=1, step=1)
        change_qty = st.number_input("Quantity to Add/Subtract (use negative for deduction)", step=1)
        
        submit_update = st.form_submit_button("Update Stock")
        
        if submit_update:
            # TODO: Replace this with your inventory_manager.py update function
            # e.g., from inventory_manager import update_stock; update_stock(prod_id, change_qty)
            st.success(f"Stock for Product ID {prod_id} updated successfully!")