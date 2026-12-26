# Employee Management System

A Python desktop application for managing employee records in MySQL. The interface uses Tkinter and connects through MySQL Connector/Python.

![Employee directory with fictional records](directory.png)

## Features

- Add, view, edit and delete employees. Confirm deletions before removing a record.
- Search by exact employee ID or by part of a name, email, phone number, department or job title.
- Validate required fields, email addresses, phone numbers and monthly salaries in INR.
- Handle duplicate emails, missing records, login failures and database errors.
- Store salaries as MySQL `DECIMAL(12, 2)` and pass record values through parameterized SQL queries.

## Run locally

Install Python 3.10 or newer with Tkinter and start MySQL Server 8.0.16 or newer. This project was tested with Python 3.14.3 and MySQL 8.0.42.

```sh
git clone https://github.com/dhruv-agja/employee-management-system.git
cd employee-management-system
python -m pip install -r requirements.txt
python main.py
```

On Windows, you can also double-click **run.bat** after installing the dependency.

1. Enter your MySQL host, port, username and password. The default local address is `127.0.0.1` on port `3306`.
2. Click **Connect**. On the first run the app creates the `employee_management` database and the `employees` table. The MySQL account needs `CREATE`, `SELECT`, `INSERT`, `UPDATE` and `DELETE` privileges on that database. The app reads the password at login and does not write it to disk.
3. Click **Add employee**, fill in the form and save. The phone number is optional. MySQL assigns each record a unique ID.
4. Press **Enter** in the search box to filter the list. Click **Show all** to clear the search. Double-click an employee to edit their details.

The directory starts empty. The screenshot uses fictional records. For a quick demo, try adding `Anika Sen`, `anika@example.com`, department `Operations`, job title `Project Lead` and salary `85000`. Search for `operations`, edit the salary, then reconnect to verify the saved change.

## Project files

| File | Purpose |
| --- | --- |
| `main.py` | Login, directory, employee form and confirmation dialogs |
| `employees.py` | Data validation, MySQL connection, search and CRUD operations |
| `schema.sql` | Table structure and database constraints |
| `test_employees.py` | Validation and database integration tests |

## Tests

Run `python -m unittest -v` for the validation tests. The MySQL tests are skipped unless you set `EMS_TEST_PORT`.

To run all six tests on a local MySQL test server, use an account with permission to create and drop a temporary test database. Each run creates a separate database named `ems_test_<random_id>` and removes it afterward.

```powershell
$env:EMS_TEST_PORT = "3306"
$env:EMS_TEST_USER = "root"
$env:EMS_TEST_PASSWORD = (Get-Credential -UserName $env:EMS_TEST_USER -Message "Local MySQL test login").GetNetworkCredential().Password
try {
    python -m unittest -v
} finally {
    Remove-Item Env:EMS_TEST_PASSWORD, Env:EMS_TEST_PORT, Env:EMS_TEST_USER
}
```
