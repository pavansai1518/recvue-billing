
import sqlite3


def create_database():

    conn = sqlite3.connect("billing.db")

    conn.execute("PRAGMA foreign_keys = ON")

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT UNIQUE NOT NULL,
            customer_id INTEGER NOT NULL,
            grand_total REAL NOT NULL,
            FOREIGN KEY (customer_id)
                REFERENCES customers(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            product_total REAL NOT NULL,
            FOREIGN KEY (order_id)
                REFERENCES orders(id)
        )
    """)

    conn.commit()
    conn.close()


class Customer:

    def __init__(self, name, phone):
        self.name = name
        self.phone = phone
        self.orders = []


class Product:

    def __init__(self, name, price, quantity):
        self.name = name
        self.price = price
        self.quantity = quantity

    def calculate_total(self):
        return self.price * self.quantity


class Order:

    def __init__(self, invoice_number):
        self.invoice_number = invoice_number
        self.products = []

    def add_product(self, product):
        self.products.append(product)

    def calculate_grand_total(self):

        grand_total = 0

        for product in self.products:
            grand_total += product.calculate_total()

        return grand_total


class Invoice:

    def __init__(self, customer, order):
        self.customer = customer
        self.order = order

    def display_invoice(self):

        print("\n========== CUSTOMER INVOICE ==========")
        print("Invoice Number:", self.order.invoice_number)
        print("Customer Name:", self.customer.name)
        print("Phone Number:", self.customer.phone)
        print("--------------------------------------")

        for product in self.order.products:

            print("Product Name:", product.name)
            print("Price: ₹", product.price)
            print("Quantity:", product.quantity)
            print("Product Total: ₹", product.calculate_total())
            print("--------------------------------------")

        print("Grand Total: ₹", self.order.calculate_grand_total())
        print("======================================")


def validate_phone(phone):

    if not phone.isdigit() or len(phone) != 10:
        return False

    return True


def register_customer(conn, customer):

    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO customers (name, phone) VALUES (?, ?)",
        (customer.name, customer.phone)
    )

    conn.commit()

def get_customer_by_phone(conn, phone):

    cursor = conn.cursor()

    cursor.execute(
        "SELECT name, phone FROM customers WHERE phone = ?",
        (phone,)
    )

    result = cursor.fetchone()

    if result is None:
        return None

    name, phone = result

    return Customer(name, phone)


def save_order(conn, customer, order):

    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM customers WHERE phone = ?",
        (customer.phone,)
    )

    result = cursor.fetchone()

    if result is None:
        print("Customer not found!")
        return

    customer_id = result[0]

    grand_total = order.calculate_grand_total()

    cursor.execute("""
        INSERT INTO orders
        (invoice_number, customer_id, grand_total)
        VALUES (?, ?, ?)
    """, (
        order.invoice_number,
        customer_id,
        grand_total
    ))

    order_id = cursor.lastrowid

    for product in order.products:

        cursor.execute("""
            INSERT INTO order_products
            (order_id, product_name, price, quantity, product_total)
            VALUES (?, ?, ?, ?, ?)
        """, (
            order_id,
            product.name,
            product.price,
            product.quantity,
            product.calculate_total()
        ))

    conn.commit()

    customer.orders.append(order)

def generate_invoice_number(conn):

    cursor = conn.cursor()

    cursor.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM orders"
    )

    next_number = cursor.fetchone()[0]

    return f"INV{next_number:03d}"


def create_order(conn, customer):

    invoice_number = generate_invoice_number(conn)

    order = Order(invoice_number)

    while True:

        product_name = input("\nEnter product name: ").strip()

        if not product_name:
            print("Product name cannot be empty.")
            continue

        try:
            price = float(input("Enter product price: "))
            quantity = int(input("Enter quantity: "))

        except ValueError:
            print("Invalid input! Enter numeric values.")
            continue

        if price <= 0 or quantity <= 0:
            print("Price and quantity must be positive.")
            continue

        product = Product(product_name, price, quantity)

        order.add_product(product)

        while True:

            choice = input(
                "Do you want to add another product? (yes/no): "
            ).strip().lower()

            if choice == "yes":
                break

            elif choice == "no":

                save_order(conn, customer, order)

                invoice = Invoice(customer, order)

                invoice.display_invoice()

                return

            else:
                print("Invalid input! Enter yes or no.")


def view_all_customers(conn):

    cursor = conn.cursor()

    cursor.execute("""
        SELECT customers.name,
               customers.phone,
               COUNT(orders.id)
        FROM customers
        LEFT JOIN orders
        ON customers.id = orders.customer_id
        GROUP BY customers.id
    """)

    results = cursor.fetchall()

    if not results:
        print("\nNo customers registered yet.")
        return

    print("\n====== REGISTERED CUSTOMERS ======")

    for name, phone, total_orders in results:

        print("\nCustomer Name:", name)
        print("Phone Number:", phone)
        print("Total Orders:", total_orders)


def view_customer_orders(conn):

    phone = input("\nEnter customer phone number: ").strip()

    if not validate_phone(phone):
        print("Invalid input! Enter a valid 10-digit phone number.")
        return

    customer = get_customer_by_phone(conn, phone)

    if customer is None:
        print("Customer not found!")
        return

    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, invoice_number, grand_total
        FROM orders
        WHERE customer_id = (
            SELECT id FROM customers WHERE phone = ?
        )
        ORDER BY id
    """, (phone,))

    orders = cursor.fetchall()

    print("\n====== CUSTOMER PURCHASE HISTORY ======")
    print("Customer Name:", customer.name)
    print("Phone Number:", customer.phone)

    if not orders:
        print("No orders found.")
        return

    for order_id, invoice_number, grand_total in orders:

        order = Order(invoice_number)

        cursor.execute("""
            SELECT product_name, price, quantity
            FROM order_products
            WHERE order_id = ?
        """, (order_id,))

        products = cursor.fetchall()

        for name, price, quantity in products:

            product = Product(name, price, quantity)

            order.add_product(product)

        invoice = Invoice(customer, order)

        invoice.display_invoice()

def main():

    conn = sqlite3.connect("billing.db")

    conn.execute("PRAGMA foreign_keys = ON")

    while True:

        print("\n====== BILLING MANAGEMENT SYSTEM ======")
        print("1. Create order for a new customer")
        print("2. Create order for an existing customer")
        print("3. View all customers")
        print("4. View specific customer's products")
        print("5. Exit")

        choice = input("\nEnter your choice: ").strip()

        if choice == "1":

            phone = input("Enter customer phone number: ").strip()

            if not validate_phone(phone):
                print("Invalid input! Enter a valid 10-digit phone number.")
                continue

            customer = get_customer_by_phone(conn, phone)

            if customer is not None:
                print("Customer already exists. Use option 2.")
                continue

            customer_name = input("Enter customer name: ").strip()

            if not customer_name:
                print("Customer name cannot be empty.")
                continue

            customer = Customer(customer_name, phone)

            register_customer(conn, customer)

            print("\nCustomer registered successfully!")

            create_order(conn, customer)

        elif choice == "2":

            view_all_customers(conn)

            phone = input("\nEnter customer phone number: ").strip()

            if not validate_phone(phone):
                print("Invalid input! Enter a valid 10-digit phone number.")
                continue

            customer = get_customer_by_phone(conn, phone)

            if customer is None:
                print("Customer not found!")
                continue

            print("\nCreating a new order for", customer.name)

            create_order(conn, customer)

        elif choice == "3":

            view_all_customers(conn)

        elif choice == "4":

            view_customer_orders(conn)

        elif choice == "5":

            print("\nThank you for using Billing Management System!")

            conn.close()

            break

        else:

            print("Invalid input! Please select 1 to 5.")


if __name__ == "__main__":

    create_database()

    try:
        main()

    except KeyboardInterrupt:
        print("\nApplication stopped.")
