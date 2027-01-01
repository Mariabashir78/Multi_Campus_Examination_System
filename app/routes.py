
from flask import (
    request,
    redirect,
    url_for,
    Blueprint,
    render_template,
    Response
)
import mysql.connector
import csv
import io
from config import Config


main = Blueprint("main", __name__)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE
    )


# ==========================================
# DASHBOARD
# ==========================================

@main.route("/")
def home():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT COUNT(*) AS total FROM campuses")
        total_campuses = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM departments")
        total_departments = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM students")
        total_students = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM teachers")
        total_teachers = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM examinations")
        total_examinations = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT
                SUM(CASE WHEN LOWER(status) IN ('ongoing', 'active')
                    THEN 1 ELSE 0 END) AS active_exams,
                SUM(CASE WHEN LOWER(status) = 'completed'
                    THEN 1 ELSE 0 END) AS completed_exams,
                SUM(CASE WHEN LOWER(status) = 'cancelled'
                    THEN 1 ELSE 0 END) AS cancelled_exams
            FROM examinations
        """)

        exam_status = cursor.fetchone()

        active_exams = exam_status["active_exams"] or 0
        completed_exams = exam_status["completed_exams"] or 0
        cancelled_exams = exam_status["cancelled_exams"] or 0

        cursor.execute("""
            SELECT
                e.exam_name,
                e.exam_code,
                e.status,
                e.start_date,
                c.campus_name
            FROM examinations e
            LEFT JOIN campuses c
                ON e.campus_id = c.campus_id
            ORDER BY e.examination_id DESC
            LIMIT 5
        """)

        recent_examinations = cursor.fetchall()

        cursor.execute("""
            SELECT
                c.campus_name,
                COUNT(e.examination_id) AS total_exams
            FROM campuses c
            LEFT JOIN examinations e
                ON c.campus_id = e.campus_id
            GROUP BY c.campus_id, c.campus_name
            ORDER BY total_exams DESC, c.campus_name
        """)

        campus_statistics = cursor.fetchall()

        max_campus_exams = max(
            [campus["total_exams"] for campus in campus_statistics],
            default=0
        )

        return render_template(
            "index.html",
            total_campuses=total_campuses,
            total_departments=total_departments,
            total_students=total_students,
            total_teachers=total_teachers,
            total_examinations=total_examinations,
            active_exams=active_exams,
            completed_exams=completed_exams,
            cancelled_exams=cancelled_exams,
            recent_examinations=recent_examinations,
            campus_statistics=campus_statistics,
            max_campus_exams=max_campus_exams
        )

    finally:
        cursor.close()
        connection.close()


# ==========================================
# CAMPUS MANAGEMENT
# ==========================================

@main.route("/campuses")
def campus_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM campuses
            ORDER BY campus_id DESC
        """)

        campuses = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "campuses.html",
        campuses=campuses
    )


@main.route("/campuses/add", methods=["GET", "POST"])
def add_campus():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_name = request.form["campus_name"].strip()
        campus_code = request.form["campus_code"].strip()
        address = request.form["address"].strip()
        city = request.form["city"].strip()
        phone = request.form["phone"].strip()
        email = request.form["email"].strip()

        try:
            cursor.execute("""
                INSERT INTO campuses
                (campus_name, campus_code, address, city, phone, email)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                campus_name,
                campus_code,
                address,
                city,
                phone,
                email
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.campus_management"))

    cursor.close()
    connection.close()

    return render_template("add_campus.html")


@main.route("/campuses/edit/<int:campus_id>", methods=["GET", "POST"])
def edit_campus(campus_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_name = request.form["campus_name"].strip()
        campus_code = request.form["campus_code"].strip()
        address = request.form["address"].strip()
        city = request.form["city"].strip()
        phone = request.form["phone"].strip()
        email = request.form["email"].strip()

        try:
            cursor.execute("""
                UPDATE campuses
                SET campus_name=%s,
                    campus_code=%s,
                    address=%s,
                    city=%s,
                    phone=%s,
                    email=%s
                WHERE campus_id=%s
            """, (
                campus_name,
                campus_code,
                address,
                city,
                phone,
                email,
                campus_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.campus_management"))

    try:
        cursor.execute(
            "SELECT * FROM campuses WHERE campus_id=%s",
            (campus_id,)
        )

        campus = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not campus:
        return "Campus not found", 404

    return render_template("edit_campus.html", campus=campus)


@main.route("/campuses/delete/<int:campus_id>", methods=["POST"])
def delete_campus(campus_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM campuses WHERE campus_id=%s",
            (campus_id,)
        )

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.campus_management"))


# ==========================================
# DEPARTMENT MANAGEMENT
# ==========================================

@main.route("/departments")
def department_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                d.department_id,
                d.department_name,
                d.department_code,
                d.description,
                c.campus_name
            FROM departments d
            JOIN campuses c ON d.campus_id = c.campus_id
            ORDER BY d.department_id DESC
        """)

        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "departments.html",
        departments=departments
    )


@main.route("/departments/add", methods=["GET", "POST"])
def add_department():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_name = request.form["department_name"].strip()
        department_code = request.form["department_code"].strip()
        description = request.form["description"].strip()

        if not department_name or not department_code:
            cursor.close()
            connection.close()
            return "Department name and code are required.", 400

        try:
            cursor.execute("""
                INSERT INTO departments
                (campus_id, department_name, department_code, description)
                VALUES (%s, %s, %s, %s)
            """, (
                campus_id,
                department_name,
                department_code,
                description
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.department_management"))

    try:
        cursor.execute("""
            SELECT campus_id, campus_name
            FROM campuses
            ORDER BY campus_name
        """)

        campuses = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "add_department.html",
        campuses=campuses
    )


@main.route("/departments/edit/<int:department_id>", methods=["GET", "POST"])
def edit_department(department_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_name = request.form["department_name"].strip()
        department_code = request.form["department_code"].strip()
        description = request.form["description"].strip()

        try:
            cursor.execute("""
                UPDATE departments
                SET campus_id=%s,
                    department_name=%s,
                    department_code=%s,
                    description=%s
                WHERE department_id=%s
            """, (
                campus_id,
                department_name,
                department_code,
                description,
                department_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.department_management"))

    try:
        cursor.execute("""
            SELECT * FROM departments
            WHERE department_id=%s
        """, (department_id,))

        department = cursor.fetchone()

        cursor.execute("""
            SELECT * FROM campuses
            ORDER BY campus_name
        """)

        campuses = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    if not department:
        return "Department not found", 404

    return render_template(
        "edit_department.html",
        department=department,
        campuses=campuses
    )


@main.route("/departments/delete/<int:department_id>", methods=["POST"])
def delete_department(department_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            DELETE FROM departments
            WHERE department_id=%s
        """, (department_id,))

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.department_management"))


# ==========================================
# STUDENT MANAGEMENT
# ==========================================

@main.route("/students")
def student_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                s.student_id,
                s.roll_number,
                s.full_name,
                s.gender,
                s.email,
                s.phone,
                c.campus_name,
                d.department_name
            FROM students s
            JOIN campuses c ON s.campus_id = c.campus_id
            JOIN departments d ON s.department_id = d.department_id
            ORDER BY s.student_id DESC
        """)

        students = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "students.html",
        students=students
    )


@main.route("/students/add", methods=["GET", "POST"])
def add_student():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_id = request.form["department_id"]
        roll_number = request.form["roll_number"].strip()
        full_name = request.form["full_name"].strip()
        gender = request.form.get("gender") or None
        date_of_birth = request.form.get("date_of_birth") or None
        email = request.form.get("email") or None
        phone = request.form.get("phone") or None
        address = request.form.get("address") or None
        admission_date = request.form.get("admission_date") or None

        if not roll_number or not full_name:
            cursor.close()
            connection.close()
            return "Roll number and student name are required.", 400

        cursor.execute("""
            SELECT department_id
            FROM departments
            WHERE department_id=%s AND campus_id=%s
        """, (department_id, campus_id))

        valid_department = cursor.fetchone()

        if not valid_department:
            cursor.close()
            connection.close()
            return "Selected department does not belong to this campus.", 400

        try:
            cursor.execute("""
                INSERT INTO students (
                    campus_id, department_id, roll_number, full_name,
                    gender, date_of_birth, email, phone, address,
                    admission_date
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                campus_id,
                department_id,
                roll_number,
                full_name,
                gender,
                date_of_birth,
                email,
                phone,
                address,
                admission_date
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.student_management"))

    try:
        cursor.execute("""
            SELECT campus_id, campus_name
            FROM campuses
            ORDER BY campus_name
        """)

        campuses = cursor.fetchall()

        cursor.execute("""
            SELECT department_id, department_name, campus_id
            FROM departments
            ORDER BY department_name
        """)

        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "add_student.html",
        campuses=campuses,
        departments=departments
    )


@main.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
def edit_student(student_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_id = request.form["department_id"]

        cursor.execute("""
            SELECT department_id
            FROM departments
            WHERE department_id=%s AND campus_id=%s
        """, (department_id, campus_id))

        if not cursor.fetchone():
            cursor.close()
            connection.close()
            return "Invalid campus or department selection", 400

        try:
            cursor.execute("""
                UPDATE students
                SET campus_id=%s,
                    department_id=%s,
                    roll_number=%s,
                    full_name=%s,
                    gender=%s,
                    date_of_birth=%s,
                    email=%s,
                    phone=%s,
                    address=%s,
                    admission_date=%s
                WHERE student_id=%s
            """, (
                campus_id,
                department_id,
                request.form["roll_number"],
                request.form["full_name"],
                request.form.get("gender"),
                request.form.get("date_of_birth") or None,
                request.form.get("email"),
                request.form.get("phone"),
                request.form.get("address"),
                request.form.get("admission_date") or None,
                student_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.student_management"))

    try:
        cursor.execute(
            "SELECT * FROM students WHERE student_id=%s",
            (student_id,)
        )

        student = cursor.fetchone()

        cursor.execute("SELECT * FROM campuses")
        campuses = cursor.fetchall()

        cursor.execute("SELECT * FROM departments")
        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    if not student:
        return "Student not found", 404

    return render_template(
        "edit_student.html",
        student=student,
        campuses=campuses,
        departments=departments
    )


@main.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM students WHERE student_id=%s",
            (student_id,)
        )

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.student_management"))


# ==========================================
# TEACHER MANAGEMENT
# ==========================================

@main.route("/teachers")
def teacher_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    search = request.args.get("search", "")

    try:
        cursor.execute("""
            SELECT
                t.teacher_id,
                t.employee_id,
                t.full_name,
                t.gender,
                t.email,
                t.phone,
                t.designation,
                c.campus_name,
                d.department_name
            FROM teachers t
            JOIN campuses c ON t.campus_id = c.campus_id
            JOIN departments d ON t.department_id = d.department_id
            WHERE t.full_name LIKE %s
               OR t.employee_id LIKE %s
            ORDER BY t.teacher_id DESC
        """, (f"%{search}%", f"%{search}%"))

        teachers = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "teachers.html",
        teachers=teachers,
        search=search
    )


@main.route("/teachers/add", methods=["GET", "POST"])
def add_teacher():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_id = request.form["department_id"]
        employee_id = request.form["employee_id"]
        full_name = request.form["full_name"]
        gender = request.form.get("gender")
        email = request.form.get("email")
        phone = request.form.get("phone")
        designation = request.form.get("designation")
        qualification = request.form.get("qualification")
        joining_date = request.form.get("joining_date") or None

        try:
            cursor.execute("""
                INSERT INTO teachers
                (campus_id, department_id, employee_id, full_name,
                 gender, email, phone, designation, qualification, joining_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                campus_id,
                department_id,
                employee_id,
                full_name,
                gender,
                email,
                phone,
                designation,
                qualification,
                joining_date
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.teacher_management"))

    try:
        cursor.execute("SELECT * FROM campuses")
        campuses = cursor.fetchall()

        cursor.execute("SELECT * FROM departments")
        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "add_teacher.html",
        campuses=campuses,
        departments=departments
    )


@main.route("/teachers/edit/<int:teacher_id>", methods=["GET", "POST"])
def edit_teacher(teacher_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        campus_id = request.form["campus_id"]
        department_id = request.form["department_id"]
        employee_id = request.form["employee_id"]
        full_name = request.form["full_name"]
        gender = request.form.get("gender")
        email = request.form.get("email")
        phone = request.form.get("phone")
        designation = request.form.get("designation")
        qualification = request.form.get("qualification")
        joining_date = request.form.get("joining_date") or None

        try:
            cursor.execute("""
                UPDATE teachers
                SET campus_id=%s,
                    department_id=%s,
                    employee_id=%s,
                    full_name=%s,
                    gender=%s,
                    email=%s,
                    phone=%s,
                    designation=%s,
                    qualification=%s,
                    joining_date=%s
                WHERE teacher_id=%s
            """, (
                campus_id,
                department_id,
                employee_id,
                full_name,
                gender,
                email,
                phone,
                designation,
                qualification,
                joining_date,
                teacher_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.teacher_management"))

    try:
        cursor.execute(
            "SELECT * FROM teachers WHERE teacher_id=%s",
            (teacher_id,)
        )

        teacher = cursor.fetchone()

        cursor.execute("SELECT * FROM campuses")
        campuses = cursor.fetchall()

        cursor.execute("SELECT * FROM departments")
        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    if not teacher:
        return "Teacher not found", 404

    return render_template(
        "edit_teacher.html",
        teacher=teacher,
        campuses=campuses,
        departments=departments
    )


@main.route("/teachers/delete/<int:teacher_id>", methods=["POST"])
def delete_teacher(teacher_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM teachers WHERE teacher_id=%s",
            (teacher_id,)
        )

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.teacher_management"))


# ==========================================
# EXAMINATION MANAGEMENT
# ==========================================

@main.route("/examinations")
def examination_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT e.*, c.campus_name, d.department_name
            FROM examinations e
            JOIN campuses c ON e.campus_id = c.campus_id
            JOIN departments d ON e.department_id = d.department_id
            ORDER BY e.examination_id DESC
        """)

        examinations = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "examinations.html",
        examinations=examinations
    )


@main.route("/examinations/add", methods=["GET", "POST"])
def add_examination():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        try:
            cursor.execute("""
                INSERT INTO examinations
                (campus_id, department_id, exam_name, exam_code,
                 exam_type, academic_year, semester, start_date,
                 end_date, total_marks, passing_marks)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                request.form["campus_id"],
                request.form["department_id"],
                request.form["exam_name"],
                request.form["exam_code"],
                request.form["exam_type"],
                request.form.get("academic_year"),
                request.form.get("semester"),
                request.form["start_date"],
                request.form["end_date"],
                request.form["total_marks"],
                request.form["passing_marks"]
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.examination_management"))

    try:
        cursor.execute("SELECT * FROM campuses")
        campuses = cursor.fetchall()

        cursor.execute("SELECT * FROM departments")
        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "add_examination.html",
        campuses=campuses,
        departments=departments
    )


@main.route("/examinations/edit/<int:examination_id>", methods=["GET", "POST"])
def edit_examination(examination_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        try:
            cursor.execute("""
                UPDATE examinations
                SET campus_id=%s,
                    department_id=%s,
                    exam_name=%s,
                    exam_code=%s,
                    exam_type=%s,
                    academic_year=%s,
                    semester=%s,
                    start_date=%s,
                    end_date=%s,
                    total_marks=%s,
                    passing_marks=%s
                WHERE examination_id=%s
            """, (
                request.form["campus_id"],
                request.form["department_id"],
                request.form["exam_name"],
                request.form["exam_code"],
                request.form["exam_type"],
                request.form.get("academic_year"),
                request.form.get("semester"),
                request.form["start_date"],
                request.form["end_date"],
                request.form["total_marks"],
                request.form["passing_marks"],
                examination_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.examination_management"))

    try:
        cursor.execute(
            "SELECT * FROM examinations WHERE examination_id=%s",
            (examination_id,)
        )

        examination = cursor.fetchone()

        cursor.execute("SELECT * FROM campuses")
        campuses = cursor.fetchall()

        cursor.execute("SELECT * FROM departments")
        departments = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    if not examination:
        return "Examination not found", 404

    return render_template(
        "edit_examination.html",
        examination=examination,
        campuses=campuses,
        departments=departments
    )


@main.route("/examinations/delete/<int:examination_id>", methods=["POST"])
def delete_examination(examination_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM examinations WHERE examination_id=%s",
            (examination_id,)
        )

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.examination_management"))


# ==========================================
# SETTINGS MANAGEMENT
# ==========================================

@main.route("/settings")
def settings_management():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT * FROM settings
            ORDER BY setting_id DESC
        """)

        settings = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "settings.html",
        settings=settings
    )


@main.route("/settings/add", methods=["GET", "POST"])
def add_setting():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        try:
            cursor.execute("""
                INSERT INTO settings
                (setting_name, setting_key, setting_value,
                 category, description)
                VALUES (%s, %s, %s, %s, %s)
            """, (
                request.form["setting_name"],
                request.form["setting_key"],
                request.form.get("setting_value"),
                request.form.get("category"),
                request.form.get("description")
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.settings_management"))

    cursor.close()
    connection.close()

    return render_template("add_setting.html")


@main.route("/settings/edit/<int:setting_id>", methods=["GET", "POST"])
def edit_setting(setting_id):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        try:
            cursor.execute("""
                UPDATE settings
                SET setting_name=%s,
                    setting_key=%s,
                    setting_value=%s,
                    category=%s,
                    description=%s
                WHERE setting_id=%s
            """, (
                request.form["setting_name"],
                request.form["setting_key"],
                request.form.get("setting_value"),
                request.form.get("category"),
                request.form.get("description"),
                setting_id
            ))

            connection.commit()

        except mysql.connector.Error as error:
            connection.rollback()
            return f"Database error: {error}", 400

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.settings_management"))

    try:
        cursor.execute(
            "SELECT * FROM settings WHERE setting_id=%s",
            (setting_id,)
        )

        setting = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not setting:
        return "Setting not found", 404

    return render_template(
        "edit_setting.html",
        setting=setting
    )


@main.route("/settings/delete/<int:setting_id>", methods=["POST"])
def delete_setting(setting_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM settings WHERE setting_id=%s",
            (setting_id,)
        )

        connection.commit()

    except mysql.connector.Error as error:
        connection.rollback()
        return f"Database error: {error}", 400

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("main.settings_management"))


# ==========================================
# REPORTS MANAGEMENT
# ==========================================

REPORT_TABLES = {
    "campuses": "campuses",
    "departments": "departments",
    "students": "students",
    "teachers": "teachers",
    "examinations": "examinations"
}

REPORT_TITLES = {
    "campuses": "Campus Reports",
    "departments": "Department Reports",
    "students": "Student Reports",
    "teachers": "Teacher Reports",
    "examinations": "Examination Reports"
}


def get_report_data(
    report_type,
    search="",
    campus_id="",
    department_id=""
):

    if report_type not in REPORT_TABLES:
        report_type = "students"

    table_name = REPORT_TABLES[report_type]

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(f"DESCRIBE `{table_name}`")
        columns = [row[0] for row in cursor.fetchall()]

        query = f"SELECT * FROM `{table_name}` WHERE 1=1"
        params = []

        if search:
            search_columns = [
                f"CAST(`{column}` AS CHAR)"
                for column in columns
            ]

            query += (
                " AND CONCAT_WS(' ', "
                + ", ".join(search_columns)
                + ") LIKE %s"
            )

            params.append(f"%{search}%")

        if campus_id and "campus_id" in columns:
            query += " AND campus_id = %s"
            params.append(campus_id)

        if department_id and "department_id" in columns:
            query += " AND department_id = %s"
            params.append(department_id)

        if columns:
            query += f" ORDER BY `{columns[0]}` DESC"

        cursor.execute(query, tuple(params))

        rows = cursor.fetchall()
        headers = [column[0] for column in cursor.description]

        records = [
            dict(zip(headers, row))
            for row in rows
        ]

        return headers, records

    finally:
        cursor.close()
        conn.close()


@main.route("/reports", methods=["GET"])
def reports_management():

    report_type = request.args.get("type", "students")
    search = request.args.get("search", "").strip()
    campus_id = request.args.get("campus_id", "")
    department_id = request.args.get("department_id", "")

    if report_type not in REPORT_TABLES:
        report_type = "students"

    headers, records = get_report_data(
        report_type,
        search,
        campus_id,
        department_id
    )

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT campus_id, campus_name
            FROM campuses
            ORDER BY campus_name
        """)

        campuses = cursor.fetchall()

        cursor.execute("""
            SELECT department_id, department_name
            FROM departments
            ORDER BY department_name
        """)

        departments = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    if request.args.get("export") == "csv":

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow(headers)

        for record in records:
            writer.writerow([
                record.get(header)
                for header in headers
            ])

        csv_data = output.getvalue()
        output.close()

        return Response(
            "\ufeff" + csv_data,
            mimetype="text/csv",
            headers={
                "Content-Disposition":
                f"attachment; filename={report_type}_report.csv"
            }
        )

    return render_template(
        "reports.html",
        report_type=report_type,
        report_title=REPORT_TITLES[report_type],
        headers=headers,
        records=records,
        campuses=campuses,
        departments=departments,
        search=search,
        selected_campus=campus_id,
        selected_department=department_id,
        total_records=len(records)
    )
