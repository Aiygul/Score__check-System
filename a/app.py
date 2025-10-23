# app.py
from flask import Flask, request, jsonify, render_template, session, make_response
from flask_cors import CORS
from db import get_conn
import mysql.connector
import pandas as pd
from datetime import datetime
import os

app = Flask(__name__)
CORS(app)
app.secret_key = os.urandom(24)

# ---------------- 登录 ----------------
@app.route("/api/<role>/login", methods=["POST"])
def login(role):
    if role not in ("admin", "teacher", "student"):
        return jsonify({"msg": "非法角色"}), 400
    data = request.get_json(force=True)
    id, pwd = data.get("id"), data.get("pwd")
    if not id or not pwd:
        return jsonify({"msg": "账号密码不能为空"}), 400
    table = role
    sql = f"SELECT 1 FROM `{table}` WHERE `id`=%s AND `pwd`=%s LIMIT 1"
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(sql, (id, pwd))
            if cur.fetchone():
                return jsonify({"msg": "ok"})
            return jsonify({"msg": "账号或密码错误"}), 401
    except mysql.connector.Error as e:
        print("SQL异常:", e)
        return jsonify({"msg": "数据库异常"}), 500

@app.route('/')
def index():
    return render_template('login.html')

# ---------------- 教师模块 ----------------
@app.route('/api/teacher/info')
def teacher_info():
    tid = request.args.get('tid') or 'T001234'
    sql = "SELECT `id`,`t_name`,`tel`,`email` FROM `teacher` WHERE `id`=%s"
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (tid,))
        return jsonify(cur.fetchone() or {})

@app.route('/api/teacher/update', methods=["POST"])
def teacher_update():
    tid = request.json.get('tid') or 'T001234'
    tel = request.json.get('tel')
    email = request.json.get('email')
    sql = "UPDATE `teacher` SET `tel`=%s,`email`=%s WHERE `id`=%s"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (tel, email, tid))
        conn.commit()
    return jsonify({"ok": 1})

@app.route('/api/teacher/courses')
def teacher_courses():
    tid = request.args.get('tid') or 'T001234'
    sql = """
        SELECT tc.course_id, c.course_name
        FROM teacher_course tc
        JOIN course c ON c.course_id = tc.course_id
        WHERE tc.teacher_id = %s
    """
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (tid,))
        return jsonify(cur.fetchall())

# ---------------- 课程开放时间段 ----------------
@app.route('/api/course/open/<course_id>')
def course_open_get(course_id):
    try:
        tid = request.args.get('tid') or 'T001234'
        sql = "SELECT start_date,end_date FROM course_open WHERE course_id=%s"
        with get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(sql, (course_id,))
            row = cur.fetchone()
            return jsonify(row or {})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'msg': str(e)}), 500

@app.route('/api/course/open/<course_id>', methods=["POST"])
def course_open_set(course_id):
    start = request.json['start_date']
    end = request.json['end_date']
    sql = """INSERT INTO course_open(course_id,start_date,end_date)
             VALUES(%s,%s,%s)
             ON DUPLICATE KEY UPDATE start_date=%s,end_date=%s"""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (course_id, start, end, start, end))
        conn.commit()
    return jsonify({"ok": 1})

# ---------------- 学生/成绩 ----------------
@app.route('/api/course/students/<course_id>')
def course_students(course_id):
    sql = """
        SELECT s.id             AS stu_id,
               s.student_name   AS stu_name,
               s.class          AS stu_class,
               COALESCE(sc.score,'') AS score
        FROM   student_score sc
        JOIN   student s ON s.id = sc.stu_id
        WHERE  sc.course_id = %s
    """
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (course_id,))
        rows = cur.fetchall()
        for r in rows:
            if r['score'] is None: r['score'] = ''
        return jsonify(rows)

@app.route('/api/score/update', methods=["POST"])
def score_update():
    data = request.json
    stu_id   = data['stu_id']
    course_id = data['course_id']
    score     = data['score']
    teacher_id = data.get('teacher_id')
    if score == '':
        score = None

    sql = """UPDATE student_score
         SET score=%s, teacher_id=%s
         WHERE stu_id=%s AND course_id=%s"""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (score,  teacher_id, stu_id, course_id))
        conn.commit()
    return jsonify({"ok": 1})

#----------导入文件----------
@app.route('/api/student/import/<course_id>', methods=["POST"])
def student_import(course_id):
    """
    接收 Excel/CSV
    必填列：学号 或 姓名
    可选列：成绩、班级
    仅导入当前课程成绩；自动添加学生
    """
    file = request.files['file']
    if not file:
        return jsonify({'msg': '未上传文件'}), 400

    try:
        if file.filename.endswith(('xlsx', 'xls')):
            df = pd.read_excel(file)
        elif file.filename.endswith('.csv'):
            import chardet
            raw = file.read()
            enc = chardet.detect(raw)['encoding'] or 'gbk'
            file.seek(0)                    
            df = pd.read_csv(file, encoding=enc)
        else:
            return jsonify({'msg': '仅支持 Excel/CSV'}), 400
    except Exception as e:
        return jsonify({'msg': '文件解析失败'}), 400

    df = df.astype(str)

    col_map = {
        '学号': ['学号', 'id', 'student_id'],
        '姓名': ['姓名', 'name', 'student_name'],
        '成绩': ['成绩', 'score', '分数'],
        '班级': ['班级', 'class', 'class_name'],
        '课程代码': ['课程代码', 'course_id'],
        '课程名称': ['课程名称', 'course_name'],
    }

    def get_col(candidates):
        for c in candidates:
            if c in df.columns:
                return c
        return None

    stu_id_col   = get_col(col_map['学号'])
    stu_name_col = get_col(col_map['姓名'])
    score_col    = get_col(col_map['成绩'])
    class_col    = get_col(col_map['班级'])
    if not (stu_id_col or stu_name_col):
        return jsonify({'msg': '缺少“学号”或“姓名”列'}), 400

    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute("SELECT course_name FROM course WHERE course_id=%s", (course_id,))
        row = cur.fetchone()
        course_name = row['course_name'] if row else course_id  # 兜底用 ID

    success = 0
    for _, row in df.iterrows():
        stu_id   = str(row.get(stu_id_col, '')).strip()
        stu_name = str(row.get(stu_name_col, '')).strip()
        score    = row.get(score_col, '').strip() or None
        cls      = str(row.get(class_col, '')).strip() or '未分班'
        teacher_id = request.headers.get('X-Teacher-ID') or request.args.get('tid')
        if not teacher_id:
            return jsonify({'msg': '缺少教师身份'}), 400

        file_course_id = row.get(get_col(col_map['课程代码']), '').strip()
        file_course_nm = row.get(get_col(col_map['课程名称']), '').strip()
        if file_course_id != course_id and file_course_nm != course_name:
            continue  # 跳过非本课程

        with get_conn() as conn, conn.cursor(dictionary=True) as cur:
            if stu_id:
                cur.execute("SELECT id FROM student WHERE id=%s", (stu_id,))
            else:
                cur.execute("SELECT id FROM student WHERE student_name=%s LIMIT 1", (stu_name,))
            stu = cur.fetchone()

            if not stu:
                if not stu_id: stu_id = stu_name  # 用姓名当 id
                cur.execute(
                    "INSERT IGNORE INTO student (id, student_name, class) VALUES (%s,%s,%s)",
                    (stu_id, stu_name, cls))
                conn.commit()
            else:
                stu_id = stu['id']

            cur.execute(
                """INSERT INTO student_score (stu_id, course_id, teacher_id, score)
                   VALUES (%s,%s,%s,%s)
                   ON DUPLICATE KEY UPDATE score=%s, teacher_id=%s""",
                (stu_id, course_id, teacher_id, score, score, teacher_id))
            conn.commit()
            success += 1

    return jsonify({'ok': 1, 'imported': success})

@app.route('/api/student/import_single/<course_id>', methods=['POST'])
def student_import_single(course_id):
    """
    单学生添加（来自弹窗）
    必填：学号、姓名、班级
    可选：成绩
    """
    data = request.json
    stu_id   = str(data['学号']).strip()
    stu_name = str(data['姓名']).strip()
    cls      = str(data['班级']).strip()
    score = str(data.get('成绩', '') or '').strip() or None

    with get_conn() as conn, conn.cursor() as cur:
        # 1. 自动添加学生（学号主键，重复则忽略）
        cur.execute(
            "INSERT IGNORE INTO student (id, pwd, student_name, class) VALUES (%s,%s,%s,%s)",
            (stu_id, stu_id, stu_name, cls))
        # 2. 写入成绩
        cur.execute(
            """INSERT INTO student_score (stu_id, course_id, teacher_id, score)
               VALUES (%s,%s,%s,%s)
               ON DUPLICATE KEY UPDATE score=%s""",
            (stu_id, course_id, None, score, score))
        conn.commit()
    return jsonify({'ok': 1})

@app.route('/api/student/export/<course_id>')
def export_grades(course_id):
    """
    导出当前课程成绩 CSV（UTF-8无BOM，Excel打开不乱码）
    """
    sql = """
        SELECT s.id            AS 学号,
               s.student_name  AS 姓名,
               s.class         AS 班级,
               COALESCE(sc.score,'') AS 成绩
        FROM   student_score sc
        JOIN   student s ON s.id = sc.stu_id
        WHERE  sc.course_id = %s
        ORDER  BY s.id
    """
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (course_id,))
        rows = cur.fetchall()

    # 1. 生成 CSV（UTF-8无BOM）
    import io, csv
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['学号', '姓名', '班级', '成绩'])
    for r in rows:
        writer.writerow([r['学号'], r['姓名'], r['班级'], r['成绩']])

    # 2. 返回文件
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = f'attachment; filename=成绩_{course_id}.csv'
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    return response

@app.route('/teacher')
def teacher():

    return render_template('teacher.html')

# 1. 学生个人信息
@app.route('/api/student/info/<stu_id>')
def student_info(stu_id):
    sql = "SELECT id, student_name, class FROM student WHERE id = %s LIMIT 1"
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (stu_id,))         
        return jsonify(cur.fetchone() or {})

# 2. 学生成绩（含教师联系方式）
@app.route('/api/student/scores/<stu_id>')
def student_scores(stu_id):
    try:
        # 1. 查时间段
        period_sql = """
            SELECT DISTINCT co.start_date, co.end_date
            FROM student_score sc
            JOIN course_open co ON co.course_id = sc.course_id
            WHERE sc.stu_id = %s
            LIMIT 1
            """
        with get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(period_sql, (stu_id,))
            period = cur.fetchone()

        now = datetime.now()
        if not period or now < period['start_date'] or now > period['end_date']:
            return jsonify({'msg': '不在成绩查看时间段内'}), 403

        # 2. 查成绩 → 直接返回中文键名
        score_sql = """
                 SELECT c.course_id   AS '课程代码',
                 c.course_name AS '课程名称',
                 t.t_name      AS '授课教师',
                 t.email       AS '教师邮箱',
                 t.tel         AS '教师电话',
                 sc.score      AS '成绩'
            FROM student_score sc
            JOIN course c ON c.course_id = sc.course_id
            LEFT JOIN teacher_course tc ON tc.course_id = sc.course_id
            LEFT JOIN teacher t ON t.id = tc.teacher_id
            WHERE sc.stu_id = %s
            """
        with get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(score_sql, (stu_id,))
            rows = cur.fetchall()
        return jsonify(rows or [])

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'msg': str(e)}), 500
        
@app.route('/api/student/period/<stu_id>')
def student_period(stu_id):
    sql = """
        SELECT DISTINCT co.start_date, co.end_date
        FROM student_score sc
        JOIN course_open co ON co.course_id = sc.course_id
        WHERE sc.stu_id = %s
        LIMIT 1
    """
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (stu_id,))
        row = cur.fetchone()
        if not row:
            return jsonify({'start': None, 'end': None})
        return jsonify({'start': row['start_date'].isoformat(), 'end': row['end_date'].isoformat()})


# 学生主页
@app.route('/student')
def student():
    return render_template('student.html')



# =====================  工具常量  =====================
ADMIN_TABLES = {
    'course': 'course',
    'teacher': 'teacher',
    'student': 'student'
}

# 中文列名（全局统一）
COL_ZH = {
    'course': {'course_id': '课程代码', 'course_name': '课程名称'},
    'teacher': {'id': '职工号', 't_name': '姓名', 'tel': '电话', 'email': '邮箱', 'pwd': '密码'},
    'student': {'id': '学号', 'student_name': '姓名', 'class': '班级', 'pwd': '密码'}
}

# =====================  统一查询  =====================
@app.route('/api/admin/list/<table>')
def admin_list(table):
    """
    通用分页+关键字查询
    对于 teacher / student 会自动把密码变成 *
    kw 可模糊匹配：职工号/姓名/电话/邮箱 或 学号/姓名/班级
    """
    if table not in ADMIN_TABLES:
        return jsonify({'msg': '非法表名'}), 400

    page = int(request.args.get('page', 1))
    size = int(request.args.get('size', 10))
    kw = request.args.get('kw', '')

    # 基础 where
    where, args = [], []

    # 关键字构造
    if kw:
        if table == 'teacher':
            where.append('(id LIKE %s OR t_name LIKE %s OR tel LIKE %s OR email LIKE %s)')
            args.extend(['%'+kw+'%'] * 4)
        elif table == 'student':
            where.append('(id LIKE %s OR student_name LIKE %s OR class LIKE %s)')
            args.extend(['%'+kw+'%'] * 3)
        else:  # course
            where.append('(course_id LIKE %s OR course_name LIKE %s)')
            args.extend(['%'+kw+'%'] * 2)

    where_sql = 'WHERE ' + ' AND '.join(where) if where else ''

    # 总数
    cnt_sql = f"SELECT COUNT(1) cnt FROM `{table}` {where_sql}"
    # 数据
    zh_cols = COL_ZH[table]  # 中文键
    sel = ','.join([f"`{en}` AS `{zh}`" for en, zh in zh_cols.items()])
    data_sql = f"SELECT {sel} FROM `{table}` {where_sql} LIMIT %s OFFSET %s"
    args.extend([size, (page-1)*size])

    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(cnt_sql, args[:-2] if where else ())
        total = cur.fetchone()['cnt']

        cur.execute(data_sql, args)
        rows = cur.fetchall()

        # 密码变 *
        for r in rows:
            if '密码' in r:
                r['密码'] = '*' * 6

        # ===== 教师表：把多门课拼成“所授课程1,课程2” =====
        if table == 'teacher':
            for r in rows:
                r['所授课程'] = teacher_courses_concat(r['职工号'])

        return jsonify({'total': total, 'rows': rows})


def teacher_courses_concat(tid):
    """返回 课程代码1(课程名1),课程代码2(课程名2)"""
    sql = """SELECT c.course_id, c.course_name
             FROM teacher_course tc
             JOIN course c ON c.course_id = tc.course_id
             WHERE tc.teacher_id = %s"""
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (tid,))
        return ','.join([f"{row['course_id']}({row['course_name']})" for row in cur.fetchall()])


# =====================  新增  =====================
@app.route('/api/admin/add/<table>', methods=['POST'])
def admin_add(table):
    if table not in ADMIN_TABLES:
        return jsonify({'msg': '非法表名'}), 400
    ch_dict = request.json.copy()          # 保留原始中文键
    if table in ('teacher', 'student') and 'pwd' not in ch_dict:
        ch_dict['pwd'] = '123456'

    cid_list = []
    # ===== 教师：同步 teacher_course =====
    if table == 'teacher':
        course_ids = ch_dict.pop('course_ids', '').strip()
        cid_list = [c.strip() for c in course_ids.split(',') if c.strip()]
        if not cid_list:
            return jsonify({'msg': '至少要选择一门课程'}), 400
        # 校验课程是否存在
        with get_conn() as conn, conn.cursor() as cur:
            placeholders = ','.join(['%s'] * len(cid_list))
            cur.execute(f'SELECT course_id FROM course WHERE course_id IN ({placeholders})',
            tuple(cid_list))
            found = {row[0] for row in cur.fetchall()}
            if len(found) != len(cid_list):
                return jsonify({'msg': '存在无效课程代码'}), 400

    # 转英文字段
    data = to_eng_key(table, ch_dict)
    cols = ','.join([f"`{k}`" for k in data])
    vals = ','.join(['%s'] * len(data))
    sql = f"INSERT INTO `{table}` ({cols}) VALUES ({vals})"

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, list(data.values()))
        if table == 'teacher':
            tid = data['id']
            cur.executemany(
                'INSERT INTO teacher_course(teacher_id,course_id) VALUES(%s,%s)',
                [(tid, cid) for cid in cid_list])
        conn.commit()
    return jsonify({'ok': 1})

@app.route('/api/admin/all_courses')
def admin_all_courses():
    sql = "SELECT course_id, course_name FROM course ORDER BY course_id"
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql)
        return jsonify(cur.fetchall())

# =====================  修改  =====================
@app.route('/api/admin/update/<table>/<pk>', methods=['POST'])
def admin_update(table, pk):
    if table not in ADMIN_TABLES:
        return jsonify({'msg': '非法表名'}), 400
    ch_dict = request.json.copy()
    if not ch_dict:
        return jsonify({'msg': '无更新内容'}), 400

    cid_list = []
    # ===== 教师：同步 teacher_course =====
    if table == 'teacher':
        course_ids = ch_dict.pop('course_ids', '').strip()
        cid_list = [c.strip() for c in course_ids.split(',') if c.strip()]
        if not cid_list:
            return jsonify({'msg': '至少要选择一门课程'}), 400
        with get_conn() as conn, conn.cursor() as cur:
            placeholders = ','.join(['%s'] * len(cid_list))
            cur.execute(f'SELECT course_id FROM course WHERE course_id IN ({placeholders})',
            tuple(cid_list))
            found = {row[0] for row in cur.fetchall()}
            if len(found) != len(cid_list):
                return jsonify({'msg': '存在无效课程代码'}), 400

    # 主表更新
    data = to_eng_key(table, ch_dict)
    if not data:                # 可能只改了课程，主表无字段
        data = {}
    set_sql = ','.join([f"`{k}`=%s" for k in data])
    with get_conn() as conn, conn.cursor() as cur:
        if data:                # 有字段才更新主表
            sql = f"UPDATE `{table}` SET {set_sql} WHERE `id`=%s"
            cur.execute(sql, list(data.values()) + [pk])
        if table == 'teacher':
            # 先删后插
            cur.execute('DELETE FROM teacher_course WHERE teacher_id=%s', (pk,))
            cur.executemany(
                'INSERT INTO teacher_course(teacher_id,course_id) VALUES(%s,%s)',
                [(pk, cid) for cid in cid_list])
        conn.commit()
    return jsonify({'ok': 1})


# =====================  删除  =====================
@app.route('/api/admin/del/<table>/<pk>', methods=['DELETE'])
def admin_del(table, pk):
    if table not in ADMIN_TABLES:
        return jsonify({'msg': '非法表名'}), 400
    # 级联外键已配置，无需手动删子表
    sql = f"DELETE FROM `{table}` WHERE `id`=%s"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (pk,))
        conn.commit()
    return jsonify({'ok': 1})


# =====================  学生成绩独立页面  =====================
@app.route('/api/admin/student/<stu_id>/scores')
def api_admin_stu_scores(stu_id):
    """
    返回该生所有成绩，带中文键 + 任课教师 + 老师ID
    可选参数 course：只查一门课
    """
    course = request.args.get('course')          # 可选过滤
    sql = """
        SELECT s.course_id                                         AS '课程代码',
               c.course_name                                       AS '课程名称',
               s.teacher_id                                        AS '老师ID',
               IFNULL(t.t_name, '无')                              AS '任课教师',
               COALESCE(s.score,'')                                AS '成绩'
        FROM student_score s
        JOIN course c ON c.course_id = s.course_id
        LEFT JOIN teacher t ON t.id = s.teacher_id
        WHERE s.stu_id = %s
    """ + (' AND s.course_id = %s ' if course else '')
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (stu_id, course) if course else (stu_id,))
        return jsonify(cur.fetchall())


# =====================  管理员改成绩  =====================
@app.route('/api/admin/student/score', methods=['POST'])
def api_admin_update_score():
    """
    接收 {学号, 课程代码, 成绩, teacher_id}
    """
    data = request.json
    stu_id     = data.get('学号')
    course_id  = data.get('课程代码')
    score      = data.get('成绩')
    teacher_id = data.get('teacher_id') or None  

    if score == '':
        score = None

    # 可选：校验该老师确实教这门课
    if teacher_id:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM teacher_course WHERE teacher_id=%s AND course_id=%s",
                (teacher_id, course_id))
            if not cur.fetchone():
                return jsonify({'msg': '所选老师不教授该课程'}), 400

    sql = """INSERT INTO student_score(stu_id, course_id, teacher_id, score)
             VALUES(%s, %s, %s, %s)
             ON DUPLICATE KEY UPDATE teacher_id=%s, score=%s"""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (stu_id, course_id, teacher_id, score, teacher_id, score))
        conn.commit()
    return jsonify({'ok': 1})


# =====================  密码明文接口（点击小眼睛用）  =====================
@app.route('/api/admin/pwd/<table>/<pk>')
def admin_get_pwd(table, pk):
    """返回明文密码，供管理员点击‘眼睛’图标时调用"""
    if table not in ('teacher', 'student'):
        return jsonify({'msg': '非法表'}), 400
    sql = f"SELECT pwd FROM `{table}` WHERE id=%s"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (pk,))
        row = cur.fetchone()
        return jsonify({'pwd': row[0] if row else ''})
    
@app.route('/admin')
def admin():
    return render_template('admin.html')

# 中文键 -> 英文字段
COL_MAP = {
    'course':   {'课程代码':'course_id', '课程名称':'course_name'},
    'teacher':  {'职工号':'id', '姓名':'t_name', '电话':'tel', '邮箱':'email', '密码':'pwd',
                 '所授课程':'course_ids'},   
    'student':  {'学号':'id', '姓名':'student_name', '班级':'class', '密码':'pwd'}
}

def to_eng_key(table, ch_dict):
    """把前端传来的中文键字典转成英文字段字典"""
    m = COL_MAP.get(table, {})
    return {m.get(k, k): v for k, v in ch_dict.items() if m.get(k, k) != '所授课程'}  

@app.route('/api/admin/teacher_courses/<tid>')
def api_teacher_courses(tid):
    sql = "SELECT course_id FROM teacher_course WHERE teacher_id=%s"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (tid,))
        return jsonify([row[0] for row in cur.fetchall()])
    
@app.route('/api/course/<course_id>/teachers')
def course_teachers(course_id):
    sql = """SELECT t.id, t.t_name
             FROM teacher_course tc
             JOIN teacher t ON t.id = tc.teacher_id
             WHERE tc.course_id = %s"""
    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(sql, (course_id,))
        return jsonify(cur.fetchall())

@app.route('/api/score/upsert', methods=['POST'])
def score_upsert():
    data = request.json
    stu_id    = data['stu_id']
    course_id = data['course_id']
    teacher_id= data['teacher_id']
    score     = data['score']

    with get_conn() as conn, conn.cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT 1 FROM teacher_course WHERE teacher_id=%s AND course_id=%s",
            (teacher_id, course_id))
        if not cur.fetchone():
            return jsonify({'msg': '所选老师不教授该课程'}), 400

        cur.execute(
            """INSERT INTO student_score(stu_id, course_id, teacher_id, score)
               VALUES(%s, %s, %s, %s)
               ON DUPLICATE KEY
               UPDATE teacher_id=%s, score=%s""",
            (stu_id, course_id, teacher_id, score, teacher_id, score))
        conn.commit()
    return jsonify({'ok': 1})


@app.route('/admin/student/<stu_id>/scores')
def admin_student_scores(stu_id):
    # 直接把学号抛给模板，HTML 里用 {{ stu_id }} 接收
    return render_template('admin_scores.html', stu_id=stu_id)

if __name__ == "__main__":
    app.run(debug=True)