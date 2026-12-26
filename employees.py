"""Validation and MySQL storage for the employee directory."""

from dataclasses import astuple, dataclass
from decimal import Decimal
from pathlib import Path
import re

import mysql.connector
from mysql.connector import errorcode

DATABASE = "employee_management"
SCHEMA = Path(__file__).with_name("schema.sql")


class ValidationError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


@dataclass(frozen=True)
class Employee:
    name: str
    email: str
    phone: str | None
    department: str
    job_title: str
    salary: Decimal

    @classmethod
    def from_form(cls, name, email, phone, department, job_title, salary):
        name, email, phone = name.strip(), email.strip().lower(), phone.strip()
        department, job_title, salary = department.strip(), job_title.strip(), salary.strip()
        if not 1 <= len(name) <= 100 or not any(c.isalpha() for c in name):
            raise ValidationError("name", "Enter a name with letters, up to 100 characters.")
        if (len(email) > 254 or ".." in email or email.startswith(".") or ".@" in email
                or not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email)):
            raise ValidationError("email", "Enter a valid email, such as name@example.com.")
        digits = re.sub(r"[\s()-]", "", phone)
        if phone and not re.fullmatch(r"\+?[0-9]{7,15}", digits):
            raise ValidationError("phone", "Phone must have 7 to 15 digits and an optional +.")
        if not 1 <= len(department) <= 80:
            raise ValidationError("department", "Enter a department, up to 80 characters.")
        if not 1 <= len(job_title) <= 80:
            raise ValidationError("job_title", "Enter a job title, up to 80 characters.")
        if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", salary):
            raise ValidationError("salary", "Enter a salary from 0 to 9999999999.99.")
        return cls(name, email, digits or None, department, job_title, Decimal(salary))


def connect(host, port, user, password):
    options = dict(host=host, port=port, user=user, password=password,
                   charset="utf8mb4", autocommit=True, connection_timeout=5)
    try:
        db = mysql.connector.connect(database=DATABASE, **options)
    except mysql.connector.Error as exc:
        if exc.errno != errorcode.ER_BAD_DB_ERROR:
            raise
        with mysql.connector.connect(**options) as setup:
            with setup.cursor() as cursor:
                cursor.execute("CREATE DATABASE IF NOT EXISTS employee_management "
                               "CHARACTER SET utf8mb4")
        db = mysql.connector.connect(database=DATABASE, **options)
    try:
        with db.cursor() as cursor:
            cursor.execute(SCHEMA.read_text(encoding="utf-8"))
    except Exception:
        db.close()
        raise
    return db


class EmployeeStore:
    def __init__(self, connection):
        self.db = connection

    def search(self, term=""):
        term = term.strip()
        query = "SELECT id, name, email, phone, department, job_title, salary FROM employees"
        params = ()
        if term:
            # LOCATE keeps % and _ literal, even for partial email searches.
            query += """ WHERE CAST(id AS CHAR) = %s OR LOCATE(%s, name)
                         OR LOCATE(%s, email) OR LOCATE(%s, phone)
                         OR LOCATE(%s, department) OR LOCATE(%s, job_title)"""
            params = (term,) * 6
        with self.db.cursor(dictionary=True) as cursor:
            cursor.execute(query + " ORDER BY id DESC", params)
            return cursor.fetchall()

    def save(self, employee, employee_id=None):
        try:
            with self.db.cursor() as cursor:
                if employee_id is None:
                    cursor.execute(
                        """INSERT INTO employees (name, email, phone, department, job_title, salary)
                           VALUES (%s, %s, %s, %s, %s, %s)""", astuple(employee))
                    return cursor.lastrowid
                cursor.execute(
                    """UPDATE employees SET name=%s, email=%s, phone=%s,
                       department=%s, job_title=%s, salary=%s WHERE id=%s""",
                    (*astuple(employee), employee_id))
                if cursor.rowcount == 0:
                    cursor.execute("SELECT id FROM employees WHERE id=%s", (employee_id,))
                    if not cursor.fetchone():
                        raise LookupError("This employee no longer exists. Refresh the list.")
                return employee_id
        except mysql.connector.IntegrityError as exc:
            if exc.errno == errorcode.ER_DUP_ENTRY:
                raise ValidationError("email", "This email is already in use.") from exc
            raise

    def delete(self, employee_id):
        with self.db.cursor() as cursor:
            cursor.execute("DELETE FROM employees WHERE id=%s", (employee_id,))
            if not cursor.rowcount:
                raise LookupError("This employee has already been deleted. Refresh the list.")
