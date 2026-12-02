import hashlib
import hmac
import re
import secrets

from mysql.connector import IntegrityError

from database import get_connection


PBKDF2_ITERATIONS = 310_000
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DUMMY_SALT = bytes.fromhex("0f" * 16)
DUMMY_HASH = hashlib.pbkdf2_hmac(
    "sha256",
    b"invalid-password",
    DUMMY_SALT,
    PBKDF2_ITERATIONS,
).hex()


def _get_connection():
    connection = get_connection()
    if connection is None:
        raise RuntimeError(
            "Could not connect to MySQL. Check that the database is running "
            "and its connection settings are correct."
        )
    return connection


def initialize_auth_schema() -> None:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_account (
                account_id TINYINT PRIMARY KEY,
                full_name VARCHAR(100) NOT NULL,
                email VARCHAR(254) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT chk_single_admin CHECK (account_id = 1)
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


def admin_exists() -> bool:
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT account_id FROM admin_account WHERE account_id = 1")
        return cursor.fetchone() is not None
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}"
        f"${salt.hex()}${derived.hex()}"
    )


def _verify_password(password: str, stored_hash: str) -> bool:
    algorithm, iterations, salt_hex, digest_hex = stored_hash.split("$")
    if algorithm != "pbkdf2_sha256":
        return False
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        int(iterations),
    ).hex()
    return hmac.compare_digest(derived, digest_hex)


def create_admin_account(full_name: str, email: str, password: str) -> dict:
    clean_name = full_name.strip()
    clean_email = email.strip().casefold()
    if not clean_name:
        raise ValueError("Full name cannot be empty.")
    if len(clean_name) > 100:
        raise ValueError("Full name cannot exceed 100 characters.")
    if not EMAIL_PATTERN.fullmatch(clean_email):
        raise ValueError("Enter a valid email address.")
    if len(clean_email) > 254:
        raise ValueError("Email address is too long.")
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT account_id FROM admin_account WHERE account_id = 1")
        if cursor.fetchone() is not None:
            raise ValueError("The initial admin account has already been created.")
        cursor.execute(
            """
            INSERT INTO admin_account
                (account_id, full_name, email, password_hash)
            VALUES (1, %s, %s, %s)
            """,
            (clean_name, clean_email, _password_hash(password)),
        )
        connection.commit()
    except IntegrityError as error:
        connection.rollback()
        if error.errno == 1062:
            raise ValueError(
                "An admin account already exists. Sign in instead."
            ) from error
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    return {"full_name": clean_name, "email": clean_email}


def authenticate_admin(email: str, password: str) -> dict | None:
    clean_email = email.strip().casefold()
    connection = _get_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT full_name, email, password_hash
            FROM admin_account
            WHERE account_id = 1 AND email = %s
            """,
            (clean_email,),
        )
        admin = cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    if admin is None:
        dummy_derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            DUMMY_SALT,
            PBKDF2_ITERATIONS,
        ).hex()
        hmac.compare_digest(dummy_derived, DUMMY_HASH)
        return None

    try:
        valid = _verify_password(password, admin["password_hash"])
    except (ValueError, TypeError):
        return None
    if not valid:
        return None

    return {"full_name": admin["full_name"], "email": admin["email"]}
