// 学生端主入口
console.log('student.js 已加载');
document.addEventListener('DOMContentLoaded', () => {
    const uid = localStorage.getItem('uid');
    if (!uid) { location.href = '/'; return; }
    loadStudentInfo(uid);
    loadScores(uid);

});

/* 1. 个人信息（只读） */
async function loadStudentInfo(uid) {
    const res = await fetch(`/api/student/info/${uid}`);
    const info = await res.json();
    document.getElementById('stuName').textContent = info.student_name || '';
    const grid = document.getElementById('infoGrid');
    grid.innerHTML = `
        <div class="info-line"><label>学号</label><span class="val">${info.id || ''}</span></div>
        <div class="info-line"><label>姓名</label><span class="val">${info.student_name || ''}</span></div>
        <div class="info-line"><label>班级</label><span class="val">${info.class || ''}</span></div>
    `;
}

/* 2. 成绩列表 + 教师点击弹层 */
async function loadScores(uid) {
    const res = await fetch(`/api/student/scores/${uid}`);
    const list = await res.json();
    const tbody = document.getElementById('scoreTbody');
    const empty = document.getElementById('scoreEmpty');
    tbody.innerHTML = '';
    if (!list.length) { empty.style.display = 'block'; return; }
    empty.style.display = 'none';
    list.forEach(r => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
        <td>${r['课程代码']}</td>
        <td>${r['课程名称']}</td>
        <td><span class="teacher-name" onclick="showTeacher('${r['授课教师']}','${r['教师邮箱']}','${r['教师电话']}')">${r['授课教师']}</span></td>
        <td>${r['成绩'] === null ? '未录入' : r['成绩']}</td>`;;
        tbody.appendChild(tr);
    });
}

/* 3. 教师信息弹层 + 一键复制 */
function showTeacher(name, email, phone) {
    document.getElementById('modalTitle').textContent = `教师信息 - ${name}`;
    document.getElementById('tName').value  = name;
    document.getElementById('tEmail').value = email;
    document.getElementById('tPhone').value = phone;
    document.getElementById('teacherModal').style.display = 'block';
}
function closeModal() {
    document.getElementById('teacherModal').style.display = 'none';
}
function closeIfOutside(e) {
    if (e.target.classList.contains('modal')) closeModal();
}
function copyAll() {
    const name  = document.getElementById('tName').value;
    const email = document.getElementById('tEmail').value;
    const phone = document.getElementById('tPhone').value;
    const text = `姓名：${name}\n邮箱：${email}\n电话：${phone}`;
    navigator.clipboard.writeText(text).then(() => alert('已复制到剪贴板！'));
}
function logout() {
    localStorage.clear();
    location.href = '/';
}

async function checkPeriod() {
    const uid = localStorage.getItem('uid');
    const res = await fetch(`/api/student/period/${uid}`);
    const { start, end } = await res.json();
    const now = new Date();
    const allowed = start && end && new Date(start) <= now && now <= new Date(end);
    window.__scoreAllowed = allowed; // 全局标记
    if (!allowed) {
        document.getElementById('scoreTbody').innerHTML = '';
        document.getElementById('scoreEmpty').style.display = 'block';
        document.getElementById('scoreEmpty').textContent = '当前不在成绩查看时间段内';
    } else {
        loadScores(uid); 
    }
}


checkPeriod();
setInterval(checkPeriod, 30000); 