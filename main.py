from decimal import Decimal

import pandas as pd
import streamlit as st
from mysql.connector import Error

from admin_auth import (
    authenticate_admin,
    create_admin_account,
    initialize_auth_schema,
    admin_exists,
)
from inventory_service import (
    add_product,
    delete_product,
    get_dashboard_metrics,
    get_recent_sales,
    get_sales_report,
    initialize_inventory_schema,
    list_low_stock_products,
    list_products,
    record_sale,
    restock_product,
    search_products,
    update_product,
)


st.set_page_config(
    page_title="Stockroom | Admin",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAVIGATION = [
    "Dashboard",
    "View all products",
    "Search product",
    "Add product",
    "Update product",
    "Delete product",
    "Restock product",
    "Record sale",
    "Low stock report",
    "Sales and revenue",
]


def apply_app_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --brand-primary: #7C3AED;
            --brand-dark: #5B21B6;
            --brand-light: #EDE9FE;
            --brand-hover: #6D28D9;
            --app-background: #F8FAFC;
            --sidebar-background: #1F2937;
            --card-background: #FFFFFF;
            --border-color: #E5E7EB;
            --text-primary: #111827;
            --text-secondary: #6B7280;
            --success-color: #16A34A;
            --warning-color: #F59E0B;
            --danger-color: #DC2626;
            --input-background: #F9FAFB;
        }

        [data-testid="stAppViewContainer"] {
            background: var(--app-background);
        }

        [data-testid="stHeader"] {
            background: var(--card-background); 
            border-bottom: 1px solid var(--border-color);
        }

        [data-testid="stSidebar"] {
            background: var(--sidebar-background);
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {
            color: #FFFFFF;
        }

        [data-testid="stSidebar"] [role="radiogroup"] label {
            border-radius: 10px;
            padding: 0.35rem 0.65rem;
            transition: background-color 140ms ease, color 140ms ease;
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:hover {
            background: var(--brand-dark);
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
            background: var(--brand-primary);
        }

        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) * {
            color: #FFFFFF;
        }

        [data-testid="stMetric"] {
            background: var(--card-background);
            border-color: var(--border-color);
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(17, 24, 39, 0.04);
            padding: 1rem 1.1rem;
        }

        [data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--card-background);
            border-color: var(--border-color);
            border-radius: 12px;
        }

        [data-testid="stForm"] {
            background: var(--card-background);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 1.25rem;
        }

        input, textarea, [data-baseweb="select"] > div {
            background: var(--input-background);
            border-radius: 9px;
        }

        input:focus, textarea:focus {
            border-color: var(--brand-primary);
            box-shadow: 0 0 0 1px var(--brand-primary);
        }

        [data-testid="stDataFrame"] {
            border: 1px solid var(--border-color);
            border-radius: 12px;
            overflow: hidden;
        }

        [data-testid="stButton"] button,
        [data-testid="stFormSubmitButton"] button {
            border-radius: 9px;
            transition: background-color 140ms ease, border-color 140ms ease;
        }

        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stFormSubmitButton"] button[kind="primary"] {
            background: var(--brand-primary);
            border-color: var(--brand-primary);
        }

        [data-testid="stButton"] button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
            background: var(--brand-hover);
            border-color: var(--brand-hover);
        }

        .st-key-delete_product_action button {
            background: var(--danger-color);
            border-color: var(--danger-color);
            color: #FFFFFF;
        }

        .st-key-delete_product_action button:hover {
            background: var(--danger-color);
            border-color: var(--danger-color);
            opacity: 0.9;
        }

        @media (max-width: 640px) {
            [data-testid="stMainBlockContainer"] {
                padding-left: 1rem;
                padding-right: 1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def display_database_error(error: Error) -> None:
    st.error(f"Database operation failed: {error.msg}")


def product_table(
    products: list[dict],
    *,
    key: str = "products",
    show_filters: bool = False,
) -> None:
    if not products:
        st.info("No products found.")
        return

    visible_products = products
    if show_filters:
        search_column, category_column = st.columns([1.5, 1])
        query = search_column.text_input(
            "Filter products",
            placeholder="Search by name or category",
            icon=":material/search:",
            key=f"{key}_filter",
        ).strip().casefold()
        categories = sorted({item["category"] for item in products})
        selected_categories = category_column.multiselect(
            "Category",
            categories,
            key=f"{key}_categories",
        )
        visible_products = [
            item
            for item in products
            if (not query or query in item["name"].casefold()
                or query in item["category"].casefold())
            and (not selected_categories or item["category"] in selected_categories)
        ]

    if not visible_products:
        st.info("No products match the selected filters.")
        return

    page_size = st.selectbox(
        "Rows per page",
        [10, 25, 50],
        key=f"{key}_page_size",
        label_visibility="collapsed",
    )
    page_count = (len(visible_products) + page_size - 1) // page_size
    page_key = f"{key}_page"
    current_page = min(st.session_state.get(page_key, 1), page_count)
    if current_page < 1:
        current_page = 1

    if page_count > 1:
        previous_column, status_column, next_column = st.columns([1, 3, 1])
        if previous_column.button(
            "Previous",
            key=f"{key}_previous",
            disabled=current_page <= 1,
        ):
            current_page -= 1
        if next_column.button(
            "Next",
            key=f"{key}_next",
            disabled=current_page >= page_count,
        ):
            current_page += 1
        status_column.caption(
            f"Page {current_page} of {page_count}"
        )
    else:
        current_page = 1

    st.session_state[page_key] = current_page

    start = (current_page - 1) * page_size
    end = min(start + page_size, len(visible_products))
    st.caption(f"Showing {start + 1}–{end} of {len(visible_products)} products.")

    rows = [
        {
            "ID": item["product_id"],
            "Product": item["name"],
            "Category": item["category"],
            "Price (₹)": float(item["price"]),
            "In stock": item["quantity"],
            "Minimum stock": item["min_stock_level"],
        }
        for item in visible_products[start:end]
    ]
    st.dataframe(
        pd.DataFrame(rows),
        column_config={
            "Price (₹)": st.column_config.NumberColumn(
                "Price (₹)",
                format="%.2f",
            ),
        },
        hide_index=True,
        alt="Inventory products and stock levels",
    )


def authenticate() -> bool:
    if st.session_state.get("authenticated", False):
        return True

    try:
        initialize_inventory_schema()
        initialize_auth_schema()
        account_exists = admin_exists()
    except (Error, RuntimeError) as error:
        st.error(
            "Could not connect to the inventory database. Check that MySQL is "
            "running, the configured database exists, and the connection "
            "settings in database.py are correct."
        )
        st.caption(str(error))
        return False

    st.title("Inventory management")
    st.caption("Sign in to manage products, stock, and sales.")

    login_tab, signup_tab = st.tabs(["Admin login", "Admin sign-up"])

    with login_tab:
        with st.form("admin_login_form"):
            email = st.text_input("Email", autocomplete="email")
            password = st.text_input(
                "Password",
                type="password",
                autocomplete="current-password",
            )
            submitted = st.form_submit_button(
                "Log in",
                type="primary",
                width="stretch",
            )

        if submitted:
            try:
                admin = authenticate_admin(email, password)
            except Error as error:
                display_database_error(error)
            except RuntimeError as error:
                st.error(str(error))
            else:
                if admin is None:
                    st.error("Email or password is incorrect.")
                else:
                    st.session_state["authenticated"] = True
                    st.session_state["admin"] = admin
                    st.rerun()

    with signup_tab:
        if account_exists:
            st.info(
                "Admin sign-up is available only during initial setup. "
                "The first administrator account has already been created."
            )
        else:
            st.write("Create the first administrator account for this inventory.")
            with st.form("admin_signup_form"):
                full_name = st.text_input("Full name", max_chars=100)
                signup_email = st.text_input("Email", autocomplete="email")
                new_password = st.text_input(
                    "Password",
                    type="password",
                    autocomplete="new-password",
                    help="Use at least 8 characters.",
                )
                confirm_password = st.text_input(
                    "Confirm password",
                    type="password",
                    autocomplete="new-password",
                )
                submitted = st.form_submit_button(
                    "Create admin account",
                    type="primary",
                    width="stretch",
                )

            if submitted:
                if new_password != confirm_password:
                    st.error("The passwords do not match.")
                else:
                    try:
                        admin = create_admin_account(
                            full_name,
                            signup_email,
                            new_password,
                        )
                    except ValueError as error:
                        st.error(str(error))
                    except Error as error:
                        display_database_error(error)
                    except RuntimeError as error:
                        st.error(str(error))
                    else:
                        st.session_state["authenticated"] = True
                        st.session_state["admin"] = admin
                        st.rerun()

    return False


def render_dashboard() -> None:
    st.title("Dashboard")
    st.caption("A live overview of your inventory and sales.")
    products = list_products()
    metrics = get_dashboard_metrics()
    low_stock = [
        item for item in products if item["quantity"] <= item["min_stock_level"]
    ]
    out_of_stock = [item for item in products if item["quantity"] == 0]
    inventory_value = sum(
        (
            Decimal(str(item["price"])) * int(item["quantity"])
            for item in products
        ),
        Decimal("0"),
    )

    metric_definitions = [
        (
            "Total products",
            metrics["product_count"],
            ":material/inventory_2:",
            "Products currently in your catalog",
        ),
        (
            "Total stock quantity",
            metrics["stock_units"],
            ":material/warehouse:",
            "Units currently available across all products",
        ),
        (
            "Low stock products",
            len(low_stock),
            ":material/priority_high:",
            "Products at or below their minimum stock level",
        ),
        (
            "Out of stock",
            len(out_of_stock),
            ":material/remove_shopping_cart:",
            "Products with no units available",
        ),
        (
            "Inventory value",
            f"₹{inventory_value:,.2f}",
            ":material/account_balance_wallet:",
            "Current quantity multiplied by each product price",
        ),
    ]
    metric_columns = st.columns(3)
    for column, (label, value, icon, help_text) in zip(
        metric_columns,
        metric_definitions[:3],
    ):
        column.metric(label, value, icon=icon, help=help_text, border=True)
    lower_metric_columns = st.columns(2)
    for column, (label, value, icon, help_text) in zip(
        lower_metric_columns,
        metric_definitions[3:],
    ):
        column.metric(label, value, icon=icon, help=help_text, border=True)

    overview_column, alerts_column = st.columns([1.4, 1])
    with overview_column:
        with st.container(border=True):
            st.subheader("Inventory overview")
            if products:
                inventory_by_category = pd.DataFrame(
                    [
                        {
                            "Category": item["category"],
                            "Inventory value (₹)": float(
                                Decimal(str(item["price"]))
                                * int(item["quantity"])
                            ),
                        }
                        for item in products
                    ]
                )
                inventory_by_category = (
                    inventory_by_category.groupby("Category", as_index=False)
                    .sum()
                    .sort_values("Inventory value (₹)", ascending=False)
                )
                st.bar_chart(
                    inventory_by_category,
                    x="Category",
                    y="Inventory value (₹)",
                    alt="Current inventory value by product category",
                )
            else:
                st.info("Add products to see inventory value by category.")

    with alerts_column:
        with st.container(border=True):
            st.subheader("Low-stock alerts")
            if low_stock:
                product_table(low_stock, key="dashboard_low_stock")
            else:
                st.success("All products are above their minimum stock levels.")

    activity_column, recent_products_column = st.columns(2)
    with activity_column:
        with st.container(border=True):
            st.subheader("Recent stock activity")
            recent_sales = get_recent_sales()
            if recent_sales:
                activity_rows = [
                    {
                        "Product": item["name"],
                        "Units sold": item["quantity_sold"],
                        "Sale total (₹)": float(item["total_amount"]),
                        "Date": item["sale_date"],
                    }
                    for item in recent_sales
                ]
                st.dataframe(
                    pd.DataFrame(activity_rows),
                    hide_index=True,
                    alt="Most recent recorded inventory sales",
                )
            else:
                st.info("No sales activity has been recorded yet.")
            st.caption("Sales are tracked; restock activity is not stored.")

    with recent_products_column:
        with st.container(border=True):
            st.subheader("Recently added products")
            if products:
                newest_products = sorted(
                    products,
                    key=lambda item: item["product_id"],
                    reverse=True,
                )[:5]
                product_table(
                    newest_products,
                    key="dashboard_recent_products",
                )
                st.caption(
                    "Ordered by product ID; creation timestamps are not stored."
                )
            else:
                st.info("New products will appear here after they are added.")

    with st.container(border=True):
        st.subheader("Sales revenue by product")
        report = get_sales_report()
        if report["products"]:
            chart_rows = [
                {
                    "Product": item["name"],
                    "Revenue (₹)": float(item["revenue"]),
                }
                for item in report["products"]
            ]
            st.bar_chart(
                pd.DataFrame(chart_rows),
                x="Product",
                y="Revenue (₹)",
                alt="Lifetime revenue by product",
            )
        else:
            st.info("No sales have been recorded yet.")


def render_all_products() -> None:
    st.title("All products")
    products = list_products()
    st.caption(f"{len(products)} products in your catalog.")
    product_table(products, key="all_products", show_filters=True)


def render_search() -> None:
    st.title("Search products")
    query = st.text_input(
        "Search by product name or category",
        type="search",
        placeholder="For example, laptop or accessories",
        key="product_search_input",
    )
    if not query.strip():
        st.info("Enter a product name or category to search.")
        return

    products = search_products(query.strip())
    st.caption(f"{len(products)} matching products.")
    product_table(products, key="search_results")


def render_add_product() -> None:
    st.title("Add product")
    with st.form("add_product_form"):
        name = st.text_input("Product name", max_chars=100)
        category = st.text_input("Category", max_chars=50)
        left, right = st.columns(2)
        price = left.number_input(
            "Price (₹)",
            min_value=0.01,
            value=0.01,
            step=0.01,
            format="%.2f",
        )
        quantity = right.number_input(
            "Initial quantity",
            min_value=0,
            value=0,
            step=1,
        )
        minimum = st.number_input(
            "Minimum stock level",
            min_value=0,
            value=5,
            step=1,
        )
        submitted = st.form_submit_button(
            "Add product",
            type="primary",
        )

    if submitted:
        try:
            product_id = add_product(
                name,
                category,
                price,
                quantity,
                minimum,
            )
        except ValueError as error:
            st.error(str(error))
        except Error as error:
            display_database_error(error)
        else:
            st.success(f"Product added successfully (ID {product_id}).")


def render_update_product() -> None:
    st.title("Update product")
    products = list_products()
    if not products:
        st.info("Add a product before trying to update one.")
        return

    selected = st.selectbox(
        "Choose a product",
        products,
        format_func=lambda item: (
            f"#{item['product_id']} · {item['name']} "
            f"({item['quantity']} in stock)"
        ),
    )
    with st.form("update_product_form"):
        name = st.text_input(
            "Product name",
            value=selected["name"],
            max_chars=100,
        )
        category = st.text_input(
            "Category",
            value=selected["category"],
            max_chars=50,
        )
        left, right = st.columns(2)
        price = left.number_input(
            "Price (₹)",
            min_value=0.01,
            value=float(selected["price"]),
            step=0.01,
            format="%.2f",
        )
        quantity = right.number_input(
            "Quantity",
            min_value=0,
            value=int(selected["quantity"]),
            step=1,
        )
        minimum = st.number_input(
            "Minimum stock level",
            min_value=0,
            value=int(selected["min_stock_level"]),
            step=1,
        )
        submitted = st.form_submit_button(
            "Save changes",
            type="primary",
        )

    if submitted:
        try:
            update_product(
                selected["product_id"],
                name,
                category,
                price,
                quantity,
                minimum,
            )
        except ValueError as error:
            st.error(str(error))
        except Error as error:
            display_database_error(error)
        else:
            st.success("Product details updated.")


def render_delete_product() -> None:
    st.title("Delete product")
    products = list_products()
    if not products:
        st.info("There are no products to delete.")
        return

    selected = st.selectbox(
        "Choose a product",
        products,
        format_func=lambda item: (
            f"#{item['product_id']} · {item['name']} "
            f"({item['quantity']} in stock)"
        ),
    )
    st.warning(
        f"This will permanently delete **{selected['name']}** from your catalog."
    )
    confirmed = st.checkbox("I understand this action cannot be undone.")
    if st.button(
        "Delete product",
        type="primary",
        disabled=not confirmed,
        key="delete_product_action",
    ):
        try:
            delete_product(selected["product_id"])
        except ValueError as error:
            st.error(str(error))
        except Error as error:
            display_database_error(error)
        else:
            st.success("Product deleted.")
            st.rerun()


def render_restock() -> None:
    st.title("Restock product")
    products = list_products()
    if not products:
        st.info("Add a product before recording a restock.")
        return

    selected = st.selectbox(
        "Choose a product",
        products,
        format_func=lambda item: (
            f"#{item['product_id']} · {item['name']} "
            f"({item['quantity']} currently in stock)"
        ),
    )
    with st.form("restock_form"):
        amount = st.number_input(
            "Quantity to add",
            min_value=1,
            value=1,
            step=1,
        )
        submitted = st.form_submit_button(
            "Restock",
            type="primary",
        )

    if submitted:
        try:
            new_quantity = restock_product(
                selected["product_id"],
                amount,
            )
        except ValueError as error:
            st.error(str(error))
        except Error as error:
            display_database_error(error)
        else:
            st.success(
                f"{selected['name']} restocked. New quantity: {new_quantity}."
            )


def render_record_sale() -> None:
    st.title("Record sale")
    products = list_products()
    available = [item for item in products if item["quantity"] > 0]
    if not available:
        st.info("There are no products currently available to sell.")
        return

    selected = st.selectbox(
        "Product",
        available,
        format_func=lambda item: (
            f"#{item['product_id']} · {item['name']} "
            f"({item['quantity']} available)"
        ),
    )
    with st.form("record_sale_form"):
        quantity = st.number_input(
            "Quantity sold",
            min_value=1,
            max_value=int(selected["quantity"]),
            value=1,
            step=1,
        )
        submitted = st.form_submit_button(
            "Record sale",
            type="primary",
        )

    if submitted:
        try:
            sale = record_sale(selected["product_id"], quantity)
        except ValueError as error:
            st.error(str(error))
        except Error as error:
            display_database_error(error)
        else:
            st.success(
                f"Sale recorded: {sale['quantity']} × {sale['name']} "
                f"for ₹{sale['total']:.2f}. "
                f"Remaining stock: {sale['remaining']}."
            )


def render_low_stock() -> None:
    st.title("Low stock report")
    products = list_low_stock_products()
    st.caption("Products at or below their configured minimum stock level.")
    product_table(products)


def render_sales_report() -> None:
    st.title("Sales and revenue")
    report = get_sales_report()
    metric_columns = st.columns(3)
    metric_columns[0].metric(
        "Transactions",
        report["transaction_count"],
        border=True,
    )
    metric_columns[1].metric(
        "Units sold",
        report["units_sold"],
        border=True,
    )
    metric_columns[2].metric(
        "Total revenue",
        f"₹{report['total_revenue']:,.2f}",
        border=True,
    )

    st.subheader("Product performance")
    rows = [
        {
            "Product": item["name"],
            "Units sold": item["units_sold"],
            "Revenue (₹)": float(item["revenue"]),
        }
        for item in report["products"]
    ]
    if rows:
        st.dataframe(
            pd.DataFrame(rows),
            hide_index=True,
            alt="Sales and revenue grouped by product",
        )
        st.bar_chart(
            pd.DataFrame(rows),
            x="Product",
            y="Revenue (₹)",
            alt="Revenue grouped by product",
        )
    else:
        st.info("No sales have been recorded yet.")


def render_top_bar(admin: dict) -> None:
    with st.container(border=True):
        heading_column, search_column, alert_column, profile_column = st.columns(
            [1.2, 2.4, 0.7, 1.2],
            vertical_alignment="center",
        )
        heading_column.markdown("**Inventory workspace**")

        with search_column:
            with st.form("global_search_form"):
                query_column, submit_column = st.columns([4, 1])
                query = query_column.text_input(
                    "Search products",
                    placeholder="Search products...",
                    icon=":material/search:",
                    label_visibility="collapsed",
                    key="global_search",
                )
                submitted = submit_column.form_submit_button(
                    "Search",
                    type="primary",
                    width="stretch",
                )
            if submitted:
                if query.strip():
                    st.session_state["product_search_input"] = query.strip()
                    st.session_state["current_page"] = "Search product"
                    st.rerun()
                else:
                    st.warning("Enter a product name or category to search.")

        if alert_column.button(
            "Alerts",
            icon=":material/notifications:",
            help="Open the low-stock report",
            width="stretch",
        ):
            st.session_state["current_page"] = "Low stock report"
            st.rerun()

        profile_column.markdown(
            f":material/account_circle: **{admin.get('full_name', 'Administrator')}**"
        )


def render_admin_app() -> None:
    admin = st.session_state.get("admin", {})
    render_top_bar(admin)

    with st.sidebar:
        st.markdown(":material/inventory_2: **Stockroom**")
        st.caption("INVENTORY MANAGEMENT")
        page = st.radio(
            "Workspace",
            NAVIGATION,
            key="current_page",
            label_visibility="collapsed",
        )
        st.divider()
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.clear()
            st.rerun()

    try:
        if page == "Dashboard":
            render_dashboard()
        elif page == "View all products":
            render_all_products()
        elif page == "Search product":
            render_search()
        elif page == "Add product":
            render_add_product()
        elif page == "Update product":
            render_update_product()
        elif page == "Delete product":
            render_delete_product()
        elif page == "Restock product":
            render_restock()
        elif page == "Record sale":
            render_record_sale()
        elif page == "Low stock report":
            render_low_stock()
        elif page == "Sales and revenue":
            render_sales_report()
    except Error as error:
        display_database_error(error)
    except RuntimeError as error:
        st.error(str(error))


if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

apply_app_styles()

if authenticate():
    render_admin_app()
