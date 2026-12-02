
class Product:
    def __init__(self, name, category, price, quantity, min_stock_level=5):
        self.name = name
        self.category = category
        self.price = price
        self.quantity = quantity
        self.min_stock_level = min_stock_level

    def __str__(self):
        return (
            f"Product: {self.name} | "
            f"Category: {self.category} | "
            f"Price: {self.price} | "
            f"Quantity: {self.quantity}"
        )
