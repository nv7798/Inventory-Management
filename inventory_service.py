from decimal import Decimal, InvalidOperation

from database import get_connection


# Shared helper: opens a database connection and fails early if the MySQL
# database is unavailable. This keeps all service functions consistent.
def _get_connection():
    connection = get_connection()
    if connection is None:
        raise RuntimeError(
            "Could not connect to MySQL. Check that the database is running "
            "and its connection settings are correct."
        )
    return connection


# Creates the required database tables for the inventory system.
# This is a setup step that is safe to run more than once because of IF NOT EXISTS.
def initialize_inventory_schema() -> None:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()

        # products stores each item available for sale.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                product_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                category VARCHAR(50) NOT NULL,
                price DECIMAL(10, 2) NOT NULL,
                quantity INT NOT NULL DEFAULT 0,
                min_stock_level INT NOT NULL DEFAULT 5
            ) ENGINE=InnoDB
            """
        )

        # sales stores every completed sale so the business can see revenue and
        # product performance over time.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sales (
                sale_id BIGINT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                quantity_sold INT NOT NULL,
                unit_price DECIMAL(10, 2) NOT NULL,
                total_amount DECIMAL(12, 2) NOT NULL,
                sale_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_sales_product_id (product_id)
            ) ENGINE=InnoDB
            """
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Convenience function for read-only queries. It returns every row as a dict,
# which makes it easy for the REST API or other callers to work with the data.
def _fetch_all(query: str, values: tuple = ()) -> list[dict]:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, values)
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Normalizes and validates product data before it is written to the database.
# This prevents invalid names, negative prices, and incorrect stock values.
def _validated_product(
    name: str,
    category: str,
    price: Decimal | float | str,
    quantity: int,
    min_stock_level: int,
) -> tuple[str, str, Decimal, int, int]:
    # Trim accidental spaces so values are consistent and not confusing.
    clean_name = name.strip()
    clean_category = category.strip()

    if not clean_name:
        raise ValueError("Product name cannot be empty.")
    if len(clean_name) > 100:
        raise ValueError("Product name cannot exceed 100 characters.")
    if not clean_category:
        raise ValueError("Category cannot be empty.")
    if len(clean_category) > 50:
        raise ValueError("Category cannot exceed 50 characters.")

    try:
        clean_price = Decimal(str(price))
    except InvalidOperation as error:
        raise ValueError("Enter a valid product price.") from error

    # Price must be a positive number and should only allow 2 decimal places to
    # match the database schema. This avoids floating-point issues.
    if not clean_price.is_finite() or clean_price <= 0:
        raise ValueError("Price must be greater than zero.")
    if clean_price.as_tuple().exponent < -2:
        raise ValueError("Price allows at most two decimal places.")

    if not isinstance(quantity, int) or quantity < 0:
        raise ValueError("Quantity must be a non-negative whole number.")
    if not isinstance(min_stock_level, int) or min_stock_level < 0:
        raise ValueError("Minimum stock level must be a non-negative whole number.")

    return (
        clean_name,
        clean_category,
        clean_price,
        quantity,
        min_stock_level,
    )


# Reads all products from the table, ordered by their database ID.
def list_products() -> list[dict]:
    return _fetch_all(
        """
        SELECT product_id, name, category, price, quantity, min_stock_level
        FROM products
        ORDER BY product_id
        """
    )


# Finds products whose name or category contains the supplied text.
# Example: searching for "phone" returns products with phone in their name.
def search_products(query: str) -> list[dict]:
    pattern = f"%{query.strip()}%"
    return _fetch_all(
        """
        SELECT product_id, name, category, price, quantity, min_stock_level
        FROM products
        WHERE name LIKE %s OR category LIKE %s
        ORDER BY product_id
        """,
        (pattern, pattern),
    )


# Adds a new product to inventory after validation.
# Returns the new product's auto-generated ID, which can be useful to callers.
def add_product(
    name: str,
    category: str,
    price: Decimal | float | str,
    quantity: int,
    min_stock_level: int,
) -> int:
    values = _validated_product(name, category, price, quantity, min_stock_level)
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO products
                (name, category, price, quantity, min_stock_level)
            VALUES (%s, %s, %s, %s, %s)
            """,
            values,
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Updates an existing product record.
# The update is rejected if the product does not exist.
def update_product(
    product_id: int,
    name: str,
    category: str,
    price: Decimal | float | str,
    quantity: int,
    min_stock_level: int,
) -> None:
    values = _validated_product(name, category, price, quantity, min_stock_level)
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE products
            SET name = %s,
                category = %s,
                price = %s,
                quantity = %s,
                min_stock_level = %s
            WHERE product_id = %s
            """,
            (*values, product_id),
        )

        # A rowcount of 0 means no row was changed, so we verify whether the
        # product exists at all before raising a user-facing error.
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT product_id FROM products WHERE product_id = %s",
                (product_id,),
            )
            if cursor.fetchone() is None:
                raise ValueError("Product not found.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Deletes a product by ID. This is a strict delete: if the product is missing,
# the caller gets a ValueError instead of a silent no-op.
def delete_product(product_id: int) -> None:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            "DELETE FROM products WHERE product_id = %s",
            (product_id,),
        )
        if cursor.rowcount != 1:
            raise ValueError("Product not found.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Increases the available quantity of a specific product.
# Returns the updated total quantity after the restock is applied.
def restock_product(product_id: int, amount: int) -> int:
    if not isinstance(amount, int) or amount <= 0:
        raise ValueError("Restock quantity must be a positive whole number.")

    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE products SET quantity = quantity + %s WHERE product_id = %s",
            (amount, product_id),
        )

        # If no row was updated, it might mean the product is missing. We verify
        # the existence before returning the new quantity.
        if cursor.rowcount != 1:
            cursor.execute(
                "SELECT quantity FROM products WHERE product_id = %s",
                (product_id,),
            )
            product = cursor.fetchone()
            if product is None:
                raise ValueError("Product not found.")
        else:
            cursor.execute(
                "SELECT quantity FROM products WHERE product_id = %s",
                (product_id,),
            )
            product = cursor.fetchone()
        connection.commit()
        return product[0]
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Processes a sale while protecting against overselling.
# The transaction locks the product row and checks the current stock before
# subtracting quantity and recording the sale.
def record_sale(product_id: int, quantity: int) -> dict:
    if not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("Sale quantity must be a positive whole number.")

    connection = _get_connection()
    cursor = None
    try:
        connection.start_transaction()
        cursor = connection.cursor()

        # FOR UPDATE prevents other transactions from changing the same product
        # while this sale is being processed.
        cursor.execute(
            """
            SELECT name, price, quantity
            FROM products
            WHERE product_id = %s
            FOR UPDATE
            """,
            (product_id,),
        )
        product = cursor.fetchone()
        if product is None:
            raise ValueError("Product not found.")

        name, price, available = product
        if quantity > available:
            raise ValueError(
                f"Insufficient stock. Only {available} units are available."
            )

        total = price * quantity
        cursor.execute(
            """
            INSERT INTO sales
                (product_id, quantity_sold, unit_price, total_amount)
            VALUES (%s, %s, %s, %s)
            """,
            (product_id, quantity, price, total),
        )
        cursor.execute(
            "UPDATE products SET quantity = quantity - %s WHERE product_id = %s",
            (quantity, product_id),
        )
        connection.commit()
        return {
            "name": name,
            "quantity": quantity,
            "total": total,
            "remaining": available - quantity,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Lists products that have reached or fallen below their minimum stock threshold.
def list_low_stock_products() -> list[dict]:
    return _fetch_all(
        """
        SELECT product_id, name, category, price, quantity, min_stock_level
        FROM products
        WHERE quantity <= min_stock_level
        ORDER BY quantity, name
        """
    )


# Builds a summary of all sales activity for reporting and dashboards.
def get_sales_report() -> dict:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)

        # Total sales summary across the whole time range in the database.
        cursor.execute(
            """
            SELECT
                COUNT(*) AS transaction_count,
                COALESCE(SUM(quantity_sold), 0) AS units_sold,
                COALESCE(SUM(total_amount), 0) AS total_revenue
            FROM sales
            """
        )
        summary = cursor.fetchone()

        # Per-product sales breakdown used to rank revenue by item.
        cursor.execute(
            """
            SELECT
                p.name,
                SUM(s.quantity_sold) AS units_sold,
                SUM(s.total_amount) AS revenue
            FROM sales s
            JOIN products p ON s.product_id = p.product_id
            GROUP BY p.product_id, p.name
            ORDER BY revenue DESC
            """
        )
        return {
            "transaction_count": summary["transaction_count"],
            "units_sold": summary["units_sold"],
            "total_revenue": summary["total_revenue"],
            "products": cursor.fetchall(),
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


# Shows the most recent sales events so staff can quickly inspect the latest
# activity without scanning the entire sales history.
def get_recent_sales() -> list[dict]:
    return _fetch_all(
        """
        SELECT
            s.sale_id,
            COALESCE(p.name, 'Deleted product') AS name,
            s.quantity_sold,
            s.total_amount,
            s.sale_date
        FROM sales s
        LEFT JOIN products p ON s.product_id = p.product_id
        ORDER BY s.sale_date DESC, s.sale_id DESC
        LIMIT 5
        """
    )


# Dashboard summary for the main inventory overview page.
# It shows how many products exist, total stock, low-stock items, and revenue.
def get_dashboard_metrics() -> dict:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)

        # Overall inventory health summary.
        cursor.execute(
            """
            SELECT
                COUNT(*) AS product_count,
                COALESCE(SUM(quantity), 0) AS stock_units,
                COALESCE(SUM(quantity <= min_stock_level), 0) AS low_stock_count
            FROM products
            """
        )
        metrics = cursor.fetchone()

        # Recent revenue from completed sales.
        cursor.execute(
            "SELECT COALESCE(SUM(total_amount), 0) AS total_revenue FROM sales"
        )
        metrics["total_revenue"] = cursor.fetchone()["total_revenue"]
        return metrics
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
