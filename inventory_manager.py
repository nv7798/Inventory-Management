
from decimal import Decimal, InvalidOperation
from mysql.connector import Error

from database import get_connection
from product import Product


# 1. ADD PRODUCT
def add_product():
    print("\n--- ADD NEW PRODUCT ---")

    name = input("Enter product name: ").strip()
    category = input("Enter product category: ").strip()

    if not name or not category:
        print("Error: Name and category cannot be empty.")
        return

    if len(name) > 100 or len(category) > 50:
        print("Error: Product name or category is too long.")
        return

    try:
        price = Decimal(input("Enter product price: ").strip())
        quantity = int(input("Enter initial quantity: ").strip())
        min_stock_level = int(
            input("Enter minimum stock level: ").strip()
        )

        if not price.is_finite() or price <= 0:
            print("Error: Price must be greater than zero.")
            return

        if price.as_tuple().exponent < -2:
            print("Error: Price allows at most two decimal places.")
            return

        if quantity < 0 or min_stock_level < 0:
            print("Error: Quantities cannot be negative.")
            return

    except (ValueError, InvalidOperation):
        print("Error: Enter a valid price and whole-number quantities.")
        return

    product = Product(
        name, category, price, quantity, min_stock_level
    )

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            INSERT INTO products
                (name, category, price, quantity, min_stock_level)
            VALUES (%s, %s, %s, %s, %s)
        """

        values = (
            product.name,
            product.category,
            product.price,
            product.quantity,
            product.min_stock_level
        )

        cursor.execute(query, values)
        connection.commit()

        print("\nProduct added successfully!")
        print("Product ID:", cursor.lastrowid)
        print("Product Name:", product.name)
        print("Stock Quantity:", product.quantity)

    except Error as e:
        connection.rollback()
        print("Error: Product could not be saved.", e)

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# 2. VIEW ALL PRODUCTS
def view_product():
    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return []

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT product_id, name, category, price,
                   quantity, min_stock_level
            FROM products
            ORDER BY product_id
        """)

        return cursor.fetchall()

    except Error as e:
        print("Error: Products could not be retrieved.", e)
        return []

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# 3. SEARCH PRODUCT BY ID
def search_product():
    print("\n--- SEARCH PRODUCT ---")

    try:
        product_id = int(
            input("Enter product ID to search: ").strip()
        )

        if product_id <= 0:
            print("Error: Product ID must be positive.")
            return

    except ValueError:
        print("Error: Enter a valid whole-number product ID.")
        return

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT product_id, name, category, price,
                   quantity, min_stock_level
            FROM products
            WHERE product_id = %s
        """, (product_id,))

        product = cursor.fetchone()

        if product is None:
            print("Product not found.")
            return

        print("\n--- PRODUCT DETAILS ---")
        print("Product ID:", product[0])
        print("Name:", product[1])
        print("Category:", product[2])
        print("Price:", product[3])
        print("Quantity:", product[4])
        print("Minimum Stock Level:", product[5])

    except Error as e:
        print("Error: Product search failed.", e)

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# 4. UPDATE PRODUCT
def update_product():
    print("\n--- UPDATE PRODUCT ---")

    try:
        product_id = int(
            input("Enter product ID to update: ").strip()
        )

        if product_id <= 0:
            print("Error: Product ID must be positive.")
            return

    except ValueError:
        print("Error: Enter a valid product ID.")
        return

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT product_id, name, category, price,
                   quantity, min_stock_level
            FROM products
            WHERE product_id = %s
        """, (product_id,))

        product = cursor.fetchone()

        if product is None:
            print("Product not found.")
            return

        print("\nCurrent Product Details")
        print("1. Name:", product[1])
        print("2. Category:", product[2])
        print("3. Price:", product[3])
        print("4. Quantity:", product[4])
        print("5. Minimum Stock Level:", product[5])
        print("0. Cancel")

        field = input("Choose the field to update: ").strip()

        # Only these predefined column names are permitted.
        fields = {
            "1": ("name", "Name"),
            "2": ("category", "Category"),
            "3": ("price", "Price"),
            "4": ("quantity", "Quantity"),
            "5": ("min_stock_level", "Minimum stock level")
        }

        if field == "0":
            print("Update cancelled.")
            return

        if field not in fields:
            print("Invalid choice.")
            return

        column, label = fields[field]
        new_value = input(
            f"Enter new {label.lower()}: "
        ).strip()

        if column in ("name", "category"):
            limit = 100 if column == "name" else 50

            if not new_value:
                print(f"Error: {label} cannot be empty.")
                return

            if len(new_value) > limit:
                print(f"Error: {label} is too long.")
                return

        elif column == "price":
            try:
                new_value = Decimal(new_value)

                if not new_value.is_finite() or new_value <= 0:
                    print("Error: Price must be greater than zero.")
                    return

                if new_value.as_tuple().exponent < -2:
                    print("Error: Price allows at most two decimal places.")
                    return

            except InvalidOperation:
                print("Error: Enter a valid price.")
                return

        elif column in ("quantity", "min_stock_level"):
            try:
                new_value = int(new_value)

                if new_value < 0:
                    print("Error: Value cannot be negative.")
                    return

            except ValueError:
                print("Error: Enter a whole number.")
                return

        query = (
            f"UPDATE products SET {column} = %s "
            "WHERE product_id = %s"
        )

        cursor.execute(query, (new_value, product_id))
        connection.commit()

        print(f"{label} updated successfully!")

    except Error as e:
        connection.rollback()
        print("Error: Product could not be updated.", e)

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

def delete_product():
    print("\n--- DELETE PRODUCT ---")

    try:
        product_id = int(
            input("Enter product ID to delete: ").strip()
        )

        if product_id <= 0:
            print("Error: Product ID must be positive.")
            return

    except ValueError:
        print("Error: Enter a valid whole-number product ID.")
        return

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT name, category, price, quantity
            FROM products
            WHERE product_id = %s
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if product is None:
            print("Product not found.")
            return

        print("\nProduct Details")
        print("Name:", product[0])
        print("Category:", product[1])
        print("Price:", product[2])
        print("Quantity:", product[3])

        confirmation = input("Are you sure you want to delete this product? (yes/no):").strip().lower()

        if confirmation != "yes":
            print("Deletion cancelled.")
            return

        cursor.execute(
            "DELETE FROM products WHERE product_id = %s",
            (product_id,)
        )

        connection.commit()

        if cursor.rowcount == 1:
            print("Product deleted successfully!")
        else:
            print("Product was not deleted.")

    except Error as e:
        connection.rollback()
        print("Error: Product could not be deleted.", e)

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()

# 6. RESTOCK PRODUCT
def restock_product():
    print("\n--- RESTOCK PRODUCT ---")

    # Get product ID
    try:
        product_id = int(input("Enter product ID: ").strip())

        if product_id <= 0:
            print("Error: Product ID must be positive.")
            return

    except ValueError:
        print("Error: Enter a valid product ID.")
        return

    # Get quantity to add
    try:
        restock_amount = int(
            input("Enter quantity to add: ").strip()
        )

        if restock_amount <= 0:
            print("Error: Quantity must be greater than zero.")
            return

    except ValueError:
        print("Error: Enter a valid whole number.")
        return

    # Connect to database
    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        # Check whether product exists
        cursor.execute(
            """
            SELECT name, quantity
            FROM products
            WHERE product_id = %s
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if product is None:
            print("Product not found.")
            return

        name = product[0]
        current_quantity = product[1]

        # Increase existing quantity
        cursor.execute(
            """
            UPDATE products
            SET quantity = quantity + %s
            WHERE product_id = %s
            """,
            (restock_amount, product_id)
        )

        connection.commit()

        print("\nStock updated successfully!")
        print("Product:", name)
        print("Previous stock:", current_quantity)
        print("Quantity added:", restock_amount)
        print("New stock:", current_quantity + restock_amount)

    except Error as e:
        connection.rollback()
        print("Error: Stock could not be updated.", e)

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()

# 7. RECORD SALE
def record_sale():
    print("\n--- RECORD SALE ---")

    # Step 1: Get product ID
    try:
        product_id = int(
            input("Enter product ID: ").strip()
        )

        if product_id <= 0:
            print("Error: Product ID must be positive.")
            return

    except ValueError:
        print("Error: Enter a valid product ID.")
        return

    # Step 2: Get quantity sold
    try:
        quantity_sold = int(
            input("Enter quantity sold: ").strip()
        )

        if quantity_sold <= 0:
            print("Error: Quantity must be greater than zero.")
            return

    except ValueError:
        print("Error: Enter a valid whole number.")
        return

    # Step 3: Connect to database
    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        connection.start_transaction()
        cursor = connection.cursor()

        # Step 4: Find product and lock its row
        cursor.execute(
            """
            SELECT name, price, quantity
            FROM products
            WHERE product_id = %s
            FOR UPDATE
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if product is None:
            print("Product not found.")
            connection.rollback()
            return

        name, price, stock = product

        # Step 5: Check available stock
        if quantity_sold > stock:
            print("Insufficient stock!")
            print("Available quantity:", stock)
            connection.rollback()
            return

        # Step 6: Calculate total amount
        total_amount = price * quantity_sold

        # Step 7: Save sale record
        cursor.execute(
            """
            INSERT INTO sales
                (product_id, quantity_sold, unit_price, total_amount)
            VALUES (%s, %s, %s, %s)
            """,
            (product_id, quantity_sold, price, total_amount)
        )

        # Step 8: Reduce product stock
        cursor.execute(
            """
            UPDATE products
            SET quantity = quantity - %s
            WHERE product_id = %s
            """,
            (quantity_sold, product_id)
        )

        # Step 9: Save both changes together
        connection.commit()

        print("\nSale recorded successfully!")
        print("Product:", name)
        print("Quantity sold:", quantity_sold)
        print("Price per unit: ₹", price)
        print("Total amount: ₹", total_amount)
        print("Remaining stock:", stock - quantity_sold)

    except Error as e:
        connection.rollback()
        print("Error: Sale could not be recorded.", e)

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# 8. LOW STOCK REPORT
def low_stock_report():
    print("\n--- LOW STOCK REPORT ---")

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT product_id, name, category,
                   quantity, min_stock_level
            FROM products
            WHERE quantity <= min_stock_level
        """)

        products = cursor.fetchall()

        if products:
            print("\nProducts with low stock:")
            print("-" * 80)

            print(
                f"{'ID':<5}{'Name':<20}{'Category':<18}"
                f"{'Quantity':<12}{'Min Stock':<10}"
            )

            print("-" * 80)

            for product in products:
                print(
                    f"{product[0]:<5}{product[1]:<20}"
                    f"{product[2]:<18}{product[3]:<12}"
                    f"{product[4]:<10}"
                )

            print("-" * 80)

        else:
            print("No low-stock products found.")

    except Error as e:
        print("Error generating low stock report:", e)

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
        # 9. SALES AND REVENUE REPORT
def sales_revenue_report():
    print("\n--- SALES & REVENUE REPORT ---")

    connection = get_connection()

    if connection is None:
        print("Could not connect to the database.")
        return

    cursor = None

    try:
        cursor = connection.cursor()

        # Get overall sales summary
        cursor.execute("""
            SELECT
                COUNT(*),
                COALESCE(SUM(quantity_sold), 0),
                COALESCE(SUM(total_amount), 0)
            FROM sales
        """)

        summary = cursor.fetchone()

        total_transactions = summary[0]
        total_quantity_sold = summary[1]
        total_revenue = summary[2]

        print("\n--- OVERALL SUMMARY ---")
        print("Total Transactions:", total_transactions)
        print("Total Products Sold:", total_quantity_sold)
        print("Total Revenue: ₹", total_revenue)

        # Get product-wise sales
        cursor.execute("""
            SELECT
                p.name,
                SUM(s.quantity_sold),
                SUM(s.total_amount)
            FROM sales s
            JOIN products p
                ON s.product_id = p.product_id
            GROUP BY p.product_id, p.name
        """)

        products = cursor.fetchall()

        print("\n--- PRODUCT-WISE SALES ---")

        if products:
            print("-" * 65)
            print(
                f"{'Product Name':<25}"
                f"{'Quantity Sold':<18}"
                f"{'Revenue (₹)':<15}"
            )
            print("-" * 65)

            for product in products:
                print(
                    f"{product[0]:<25}"
                    f"{product[1]:<18}"
                    f"{product[2]:<15}"
                )

            print("-" * 65)

        else:
            print("No sales records found.")

    except Error as e:
        print("Error generating sales report:", e)

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()