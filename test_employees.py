"""Run with python -m unittest -v. Database tests are opt-in."""

import os
import unittest
from decimal import Decimal
from uuid import uuid4

import mysql.connector

from employees import Employee, EmployeeStore, SCHEMA, ValidationError


def employee(**changed):
    fields = dict(name="Asha Rao", email="asha@example.com", phone="+91 98765-43210",
                  department="Engineering", job_title="Developer", salary="45000.50")
    return Employee.from_form(**{**fields, **changed})


class ValidationTests(unittest.TestCase):
    def test_normalization(self):
        record = employee(name="  आशा राव  ", email=" ASHA@example.com ")
        self.assertEqual(record.name, "आशा राव")
        self.assertEqual(record.email, "asha@example.com")
        self.assertEqual(record.phone, "+919876543210")
        self.assertEqual(record.salary, Decimal("45000.50"))

    def test_optional_phone_and_zero_salary(self):
        self.assertIsNone(employee(phone="").phone)
        self.assertEqual(employee(salary="0").salary, 0)

    def test_invalid_fields(self):
        for key, values in {
            "name": [" ", "123", "x" * 101],
            "email": ["bad", "a@b", "@example.com", "a b@example.com", "a@b..com"],
            "phone": ["123", "abc1234567", "1234567890123456", "---"],
            "department": ["", "x" * 81],
            "job_title": ["  ", "x" * 81],
            "salary": ["", "-1", "100.009", "NaN", "1e3", "10000000000"],
        }.items():
            for value in values:
                with self.subTest(field=key, value=value):
                    with self.assertRaises(ValidationError) as error:
                        employee(**{key: value})
                    self.assertEqual(error.exception.field, key)


@unittest.skipUnless(os.getenv("EMS_TEST_PORT"), "Set EMS_TEST_PORT for local MySQL tests")
class MySQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = mysql.connector.connect(
            host="127.0.0.1", port=int(os.environ["EMS_TEST_PORT"]),
            user=os.getenv("EMS_TEST_USER", "root"), password=os.environ["EMS_TEST_PASSWORD"],
            autocommit=True)
        cls.addClassCleanup(cls.db.close)
        # Only drop the database created successfully by this test run.
        name = "ems_test_" + uuid4().hex
        with cls.db.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE {name}")
            cls.addClassCleanup(cls.drop_test_database, name)
            cursor.execute(f"USE {name}")
            cursor.execute(SCHEMA.read_text(encoding="utf-8"))
        cls.store = EmployeeStore(cls.db)

    @classmethod
    def drop_test_database(cls, name):
        with cls.db.cursor() as cursor:
            cursor.execute(f"DROP DATABASE {name}")

    def setUp(self):
        with self.db.cursor() as cursor:
            cursor.execute("DELETE FROM employees")

    def test_crud_and_missing_records(self):
        key = self.store.save(employee())
        self.assertEqual(self.store.search()[0]["id"], key)
        updated = employee(salary="53000.10", phone="")
        self.store.save(updated, key)
        self.store.save(updated, key)  # Saving unchanged data is valid.
        row = self.store.search(str(key))[0]
        self.assertIsNone(row["phone"])
        self.assertEqual(row["salary"], Decimal("53000.10"))
        self.store.delete(key)
        self.assertEqual(self.store.search(), [])
        with self.assertRaises(LookupError):
            self.store.save(updated, key)
        with self.assertRaises(LookupError):
            self.store.delete(key)

    def test_search_and_special_characters(self):
        key = self.store.save(employee(name="Asha D'Souza"))
        for text in ("D'Sou", "asha@", "98765", "ENGINEER", "velop"):
            self.assertEqual(self.store.search(text)[0]["id"], key)
        for text in ("%", "_", "' OR 1=1 --"):
            self.assertEqual(self.store.search(text), [])

    def test_email_conflicts_on_insert_and_update(self):
        self.store.save(employee())
        second = self.store.save(employee(email="new@example.com"))
        for key in (None, second):
            with self.assertRaises(ValidationError):
                self.store.save(employee(email="ASHA@example.com"), key)
        self.assertEqual(len(self.store.search()), 2)
        self.assertEqual(self.store.search("new@")[0]["id"], second)


if __name__ == "__main__":
    unittest.main()
