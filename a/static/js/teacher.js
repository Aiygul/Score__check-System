// teacher.js
let teacherData = {};
let coursesData = [];
let currentCourse = null;
let importFile = null;

/* ================== 初始入口 ================== */
document.addEventListener('DOMContentLoaded', () => {
    Promise.all([loadTeacherInfo(), loadCourseList()]).then(() => setupEventListeners());
    setupEventListeners();
});

/* ================== 教师信息 ================== */
async function loadTeacherInfo() {
    const tid = localStorage.getItem('uid');
    if (!tid) {                 
        location.href = '/';
        return;
    }
    const res = await fetch(`/api/teacher/info?tid=${tid}`);
    const info = await res.json();

    teacherData = {
        t_name: info.t_name,
        id: info.id,
        tel: info.tel,
        email: info.email
    };

    document.getElementById('teacherName').textContent = info.t_name || '';
    document.getElementById('teacherId').textContent   = info.id   || '';
    document.getElementById('teacherPhone').value      = info.tel  || '';
    document.getElementById('teacherEmail').value      = info.email|| '';
}
async function updateContact() {
  const tel = document.getElementById('teacherPhone').value.trim();
  if (!/^1[3-9]\d{9}$/.test(tel)) {
    showErrorToast('手机号格式错误');
    return;
  }

  await fetch('/api/teacher/update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tid: localStorage.getItem('uid'), tel, email: teacherData.email })
  });

  showSuccessToast('联系方式更改成功');
  await loadTeacherInfo();
}
async function updateEmail() {
  const email = document.getElementById('teacherEmail').value.trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    showErrorToast('邮箱格式无效');
    return;
  }

  await fetch('/api/teacher/update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tid: localStorage.getItem('uid'), tel: teacherData.tel, email })
  });

  showSuccessToast('邮箱更改成功');
  await loadTeacherInfo();
}

function showSuccessToast(message = '更改成功') {
  const toast = document.getElementById('successToast');
  toast.querySelector('.toast-content').textContent = `✅ ${message}`;
  toast.classList.add('show');

  setTimeout(() => {
    toast.classList.remove('show');
  }, 2000);
}

function showErrorToast(message = '输入无效') {
  const toast = document.getElementById('errorToast');
  toast.querySelector('.toast-content').textContent = `❌ ${message}`;
  toast.classList.add('show');

  setTimeout(() => {
    toast.classList.remove('show');
  }, 2000);
}
/* ========== 1. 取课程列表（带上工号） ========== */
async function loadCourseList() {
    const tid = localStorage.getItem('uid');         
    if (!tid) { location.href = '/'; return; }        

    const res = await fetch(`/api/teacher/courses?tid=${tid}`);
    coursesData = await res.json();
    const box = document.getElementById('courseList');
    box.innerHTML = '';
    coursesData.forEach(c => {
        const li = document.createElement('li');
        li.className = 'course-item';
        li.textContent = `${c.course_name} (${c.course_id})`;
        li.onclick = (e) => selectCourse(c, e);       // ← 把 event 传进去
        box.appendChild(li);
    });
}

/* ========== 2. 选中课程（接收 event） ========== */
async function selectCourse(course, e) {
    currentCourse = course;
    console.log('选中课程', course); // 调试：看 course_id 是否存在

    // 高亮
    document.querySelectorAll('.course-item').forEach(i => i.classList.remove('active'));
    e.currentTarget.classList.add('active');

    // 切换区域
    document.getElementById('teacherInfo').style.display = 'none';
    document.getElementById('courseManagement').style.display = 'block';
    document.getElementById('currentCourseTitle').textContent = `${course.course_name} - 课程管理`;

    // 再加载时间段 & 学生
    if (course.course_id) {          // ① 有值才继续
        await loadOpenDate(course.course_id);
        await loadStudentsByCourse(course.course_id);
    } else {
        console.error('course_id 为空，无法加载时间段和学生');
    }
}

/* ========== 加载开放时间段 ========== */
async function loadOpenDate(courseId) {
    const tid = localStorage.getItem('uid');
    if (!tid || !courseId) {
        console.warn('缺失参数', { tid, courseId });
        return;
    }
    console.log('请求时间段', { courseId, tid });

    const res = await fetch(`/api/course/open/${courseId}?tid=${tid}`);
    if (!res.ok) {
        showAlert('获取时间段失败：' + res.status, 'error');
        return;
    }
    const data = await res.json();

    const gmt2local = (gmt) => {
        if (!gmt) return '';
        return new Date(gmt).toISOString().slice(0, 16); // 本地时间，去掉秒
    };

    let wrap = document.getElementById('openDateWrap');
    if (!wrap) {
        wrap = document.createElement('div');
        wrap.id = 'openDateWrap';
        wrap.className = 'open-date-bar';
        wrap.innerHTML = `
            <label>成绩查看时间段：</label>
            <input type="datetime-local" id="startDate">
            至
            <input type="datetime-local" id="endDate">
            <button class="btn btn-small btn-primary" onclick="saveOpenDate()">保存</button>`;
        const header = document.querySelector('.course-header') || document.getElementById('courseManagement');
        header.appendChild(wrap);
    }

    if (data.start_date) {
        document.getElementById('startDate').value = gmt2local(data.start_date);
        document.getElementById('endDate').value   = gmt2local(data.end_date);
    } else {
        document.getElementById('startDate').value = '';
        document.getElementById('endDate').value   = '';
    }
}
/* ====================== 教师保存时间段 + 实时回显 ====================== */
async function saveOpenDate() {
    let start = document.getElementById('startDate').value;   // YYYY-MM-DDTHH:mm
    let end   = document.getElementById('endDate').value;
    if (!start || !end) return showAlert('请选择完整时间段', 'error');

    start = start + ':00';
    end   = end   + ':00';

    const tid = localStorage.getItem('uid');
    if (!tid) { location.href = '/'; return; }

    try {
        const res = await fetch(`/api/course/open/${currentCourse.course_id}`, {
            method : 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Teacher-ID': tid
            },
            body: JSON.stringify({ start_date: start, end_date: end })
        });
        if (!res.ok) throw new Error('保存时间段失败');

        document.getElementById('startDate').value = start.slice(0, 16);
        document.getElementById('endDate').value   = end.slice(0, 16);

        ['startDate', 'endDate'].forEach(id => {
            const el = document.getElementById(id);
            el.classList.add('just-saved');
            setTimeout(() => el.classList.remove('just-saved'), 1000);
        });

        await fetch('/api/broadcast/period-changed', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ course_id: currentCourse.course_id })
        });

        showAlert('时间段已保存并更新显示', 'success');
    } catch (e) {
        showAlert(e.message, 'error');
    }
}


/* ================== 学生列表 ================== */
async function loadStudentsByCourse(courseId) {
    const res = await fetch(`/api/course/students/${courseId}`);
    const list = await res.json();
    renderStudentTable(list);
    updateStatistics(list);
}
function renderStudentTable(students) {
    const tbody = document.getElementById('studentTableBody');
    const emptyState = document.getElementById('emptyState');
    const table = document.getElementById('studentTable');
    tbody.innerHTML = '';
    if (students.length === 0) {
        table.style.display = 'none';
        emptyState.style.display = 'block';
        return;
    }
    table.style.display = 'table';
    emptyState.style.display = 'none';
    students.forEach(s => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${s.stu_id}</td>
            <td>${s.stu_name}</td>
            <td>${s.stu_class}</td>
            <td>${s.score === '' ? '未录入' : s.score}</td>
            <td class="action-cell">
                <button class="btn btn-small btn-edit" onclick="editGrade('${s.stu_id}','${s.stu_name}',${s.score === '' ? null : s.score})">编辑成绩</button>
            </td>`;
        tbody.appendChild(tr);
    });
}
function updateStatistics(students) {
    const scores = students.filter(s => s.score !== '').map(s => Number(s.score));
    document.getElementById('totalStudents').textContent = students.length;
    if (scores.length) {
        document.getElementById('avgScore').textContent = (scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(1);
        document.getElementById('maxScore').textContent = Math.max(...scores);
        document.getElementById('minScore').textContent = Math.min(...scores);
    } else {
        document.getElementById('avgScore').textContent = '-';
        document.getElementById('maxScore').textContent = '-';
        document.getElementById('minScore').textContent = '-';
    }
}

/* ================== 成绩编辑 ================== */
function editGrade(stu_id, stu_name, score) {
    document.getElementById('editStudentName').value = stu_name;
    document.getElementById('editStudentScore').value = score ?? '';
    document.getElementById('editGradeModal').style.display = 'block';
    document.getElementById('editGradeForm').onsubmit = async (e) => {
        e.preventDefault();
        const newScore = document.getElementById('editStudentScore').value;
        if (newScore === '' || (newScore >= 0 && newScore <= 100)) {
            await fetch('/api/score/update', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ stu_id, course_id: currentCourse.course_id, score: newScore === '' ? null : Number(newScore), teacher_id: localStorage.getItem('uid') })
            });
            closeModal('editGradeModal');
            showAlert('成绩已更新', 'success');
            await loadStudentsByCourse(currentCourse.course_id);
        } else {
            showAlert('请输入 0-100 之间的成绩', 'error');
        }
    };
}

/* ================== 学生导入 ================== */
function importStudentList() {
    document.getElementById('importModalTitle').textContent = '导入学生列表';
    document.getElementById('importModal').style.display = 'block';
    importFile = null;
    resetFileUploadArea();
}
function resetFileUploadArea() {
    document.querySelector('.upload-text').textContent = '点击或拖拽文件到此处上传';
    document.querySelector('.upload-hint').textContent = '支持 Excel (.xlsx, .xls) 和 CSV 格式';
    document.getElementById('fileInput').value = '';
}
function setupEventListeners() {
    const fileUploadArea = document.getElementById('fileUploadArea');
    const fileInput = document.getElementById('fileInput');
    if (fileUploadArea.dataset.listened) return;
    fileUploadArea.dataset.listened = '1';
    fileUploadArea.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', (e) => handleFile(e.target.files[0]));
    fileUploadArea.addEventListener('dragover', e => { e.preventDefault(); fileUploadArea.classList.add('dragover'); });
    fileUploadArea.addEventListener('dragleave', () => fileUploadArea.classList.remove('dragover'));
    fileUploadArea.addEventListener('drop', e => {
        e.preventDefault();
        fileUploadArea.classList.remove('dragover');
        handleFile(e.dataTransfer.files[0]);
    });
    document.getElementById('updateContactBtn')?.addEventListener('click', updateContact);
    document.getElementById('updateEmailBtn')?.addEventListener('click', updateEmail);
}
function handleFile(file) {
    if (!file) return;
    const allow = ['.xlsx', '.xls', '.csv'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!allow.includes(ext)) return showAlert('请上传 Excel 或 CSV 文件', 'error');
    importFile = file;
    document.querySelector('.upload-text').textContent = `已选择：${file.name}`;
    document.querySelector('.upload-hint').textContent = `大小：${(file.size / 1024).toFixed(2)} KB`;
}
async function confirmImport() {
    if (!importFile) return showAlert('请先选择文件', 'error');
    const fd = new FormData();
    fd.append('file', importFile);
    await fetch(`/api/student/import/${currentCourse.course_id}`, {
    method: 'POST',
    headers: {
        'X-Teacher-ID': localStorage.getItem('uid')   // ← 把老师ID放请求头
    },
    body: fd
});
    closeModal('importModal');
    showAlert('导入成功', 'success');
    await loadStudentsByCourse(currentCourse.course_id);
}

/* ================== 成绩导出 ================== */
function exportGrades() {
    const rows = Array.from(document.querySelectorAll('#studentTableBody tr'));
    if (!rows.length) return showAlert('暂无数据可导出', 'error');
    let csv = '学号,姓名,班级,成绩\n';
    rows.forEach(tr => {
        const t = Array.from(tr.querySelectorAll('td')).map(td => td.textContent).slice(0, 4);
        csv += t.join(',') + '\n';
    });
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `${currentCourse.course_name}_成绩表.csv`;
    link.click();
}

/* ================== 通用工具 ================== */
function backToTeacherInfo() {
    document.getElementById('courseManagement').style.display = 'none';
    document.getElementById('teacherInfo').style.display = 'block';
    document.querySelectorAll('.course-item').forEach(i => i.classList.remove('active'));
}
function closeModal(id) { document.getElementById(id).style.display = 'none'; }
function showAlert(msg, type) {
    const el = type === 'success' ? document.getElementById('successAlert') : document.getElementById('errorAlert');
    el.textContent = msg;
    el.style.display = 'block';
    setTimeout(() => el.style.display = 'none', 3000);
}

function logout() {
  if (confirm('确定要退出登录吗？')) {
    localStorage.removeItem('uid'); // 清除登录状态
    location.href = '/'; // 回到登录页（login.html）
  }
}

/* ========== 添加单个学生（弹窗） ========== */
function showAddStudentModal() {
    document.getElementById('addStudentModal').style.display = 'block';
    // 清空旧值
    document.getElementById('studentId').value = '';
    document.getElementById('studentName').value = '';
    document.getElementById('studentClass').value = '';
    document.getElementById('studentScore').value = '';
}

/* ========== 保存单个学生（非文件） ========== */
document.getElementById('addStudentForm').onsubmit = async (e) => {
    e.preventDefault();
    const stu_id   = document.getElementById('studentId').value.trim();
    const stu_name = document.getElementById('studentName').value.trim();
    const cls      = document.getElementById('studentClass').value.trim();
    const score    = document.getElementById('studentScore').value.trim() || null;

    if (!stu_id || !stu_name || !cls) {
        showAlert('请填写完整信息', 'error');
        return;
    }

    await fetch(`/api/student/import_single/${currentCourse.course_id}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 学号: stu_id, 姓名: stu_name, 班级: cls, 成绩: score })
    });

    closeModal('addStudentModal');
    showAlert('学生已添加', 'success');
    await loadStudentsByCourse(currentCourse.course_id);
};