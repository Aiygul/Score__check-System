
const engNameMap = {
    // 教师
    '职工号': 'id',
    '姓名': 't_name',
    '电话': 'tel',
    '邮箱': 'email',
    '密码': 'pwd',
    // 学生
    '学号': 'id',
    '学生姓名': 'student_name',
    '班级': 'class',
    // 课程
    '课程代码': 'course_id',
    '课程名称': 'course_name'
};

function logout(){
    localStorage.clear();         
    location.href = '/';         
}

let currentTab = 'course';
let page = 1, size = 10, total = 0, kw = '';

document.addEventListener('DOMContentLoaded', () => {
    if (!localStorage.getItem('uid')) { location.href = '/'; return; }
    switchTab('course');
    document.querySelectorAll('.tab-head span').forEach(span => {
        span.onclick = e => switchTab(e.target.dataset.tab);
    });
    document.getElementById('searchIpt').oninput = e => { kw = e.target.value; page = 1; loadTable(); };
});

function switchTab(tab) {
    currentTab = tab;
    document.querySelectorAll('.tab-head span').forEach(s => s.classList.remove('active'));
    document.querySelector(`span[data-tab="${tab}"]`).classList.add('active');
    page = 1;
    loadTable();
}

async function loadTable() {
    const res = await fetch(`/api/admin/list/${currentTab}?page=${page}&size=${size}&kw=${kw}`);
    const data = await res.json();
    total = data.total;
    renderTable(data.rows);
    renderPagination();
}

function renderTable(rows) {
    const head = document.getElementById('tableHead');
    const body = document.getElementById('tableBody');
    const empty = document.getElementById('empty');
    if (!rows.length) { head.innerHTML = ''; body.innerHTML = ''; empty.style.display = 'block'; return; }
    empty.style.display = 'none';

    // 表头
    const cols = Object.keys(rows[0]);
    head.innerHTML = '<tr>' + cols.map(c => `<th>${c}</th>`).join('') + '<th>操作</th></tr>';

    // 数据行
    body.innerHTML = rows.map(r => {
        let tds = cols.map(c => {
            if (c === '密码') {
                return `<td>
                          <span id="pwd-${r['职工号']||r['学号']}">${r[c]}</span>
                          <span style="cursor:pointer;margin-left:6px;" onclick="showPwd('${currentTab}','${r['职工号']||r['学号']}')">👁</span>
                        </td>`;
            }
            if (c === '所授课程') {
                return `<td>${r[c]}</td>`;
            }
            if (c === '姓名' && currentTab === 'student') {
                return `<td><a href="/admin/student/${r['学号']}/scores" style="color:#409eff">${r[c]}</a></td>`;
            }
            return `<td>${r[c]||''}</td>`;
        }).join('');
        let pk = r['职工号'] || r['学号'] || r['课程代码'];
        return `<tr>${tds}
                  <td>
                    <button class="btn-small btn-edit" onclick="editRow('${pk}')">编辑</button>
                    <button class="btn-small btn-del" onclick="delRow('${pk}')">删除</button>
                  </td>
                </tr>`;
    }).join('');
}

function showPwd(table, pk) {
    console.log('[DEBUG] 点击眼睛', table, pk);
    const span = document.getElementById(`pwd-${pk}`);
    const eye = span.nextElementSibling;          
    // 如果当前是星号，就查明文；如果是明文，就恢复星号
    if (span.dataset.plain) {                     
        span.textContent = '*'.repeat(6);
        delete span.dataset.plain;
        eye.textContent = '👁';
    } else {                                      
        fetch(`/api/admin/pwd/${table}/${pk}`)
            .then(r => r.json())
            .then(d => {
                span.textContent = d.pwd;
                span.dataset.plain = d.pwd;      
                eye.textContent = '🙈';
            });
    }
}

function renderPagination() {
    const totalPage = Math.ceil(total / size);
    let html = '';
    for (let i = 1; i <= totalPage; i++) {
        html += `<span class="${i === page ? 'active' : ''}" onclick="goPage(${i})">${i}</span>`;
    }
    document.getElementById('pagination').innerHTML = html;
}

function goPage(p) { page = p; loadTable(); }

/* ================== 增删改 ================== */
function addRow() { openModal(); }
function editRow(id) { openModal(id); }
async function delRow(id) {
    if (!confirm('确定删除？')) return;
    await fetch(`/api/admin/del/${currentTab}/${id}`, { method: 'DELETE' });
    loadTable();
}

function openModal(id = '') {
    const modal = document.getElementById('editModal');
    modal.style.display = 'block';
    document.getElementById('modalTitle').textContent = id ? '编辑' : '新增';
    const form = document.getElementById('editForm');
    form.innerHTML = '加载中...';

    fetch(`/api/admin/list/${currentTab}?size=1`)
        .then(r => r.json())
        .then(d => {
            const cols = d.rows.length ? Object.keys(d.rows[0]) : [];
            // 去掉虚拟列
            const filtered = cols;
            form.innerHTML = filtered.map(c => {
                const engName = engNameMap[c] || c;
                const readonly = (c === '职工号' || c === '学号' || c === '课程代码') && id ? 'readonly' : '';
                let input;
                if (c === '所授课程') {                       // ****** 只有这里处理一次 ******
                    input = `<select id="col-course_ids" multiple style="width:100%;height:80px">
                              <option value="">加载中...</option>
                             </select>`;
                    // 异步拉取全部课程
                    fetch('/api/admin/all_courses')
                        .then(r => r.json())
                        .then(arr => {
                            const sel = document.getElementById('col-course_ids');
                            sel.innerHTML = arr.map(o=>`<option value="${o.course_id}">${o.course_id}(${o.course_name})</option>`).join('');
                            // 回显已选课程
                            if (id) {
                                fetch(`/api/admin/teacher_courses/${id}`)
                                    .then(r=>r.json())
                                    .then(codes=>Array.from(sel.options).forEach(opt=>{
                                        if(codes.includes(opt.value)) opt.selected=true;
                                    }));
                    }});
                } else {
                    input = `<input id="col-${engName}" placeholder="${c}" ${readonly}>`;
                }
                return `<div class="form-group"><label>${c}</label>${input}</div>`;
            }).join('') +
            `<div class="form-actions">
                <button type="button" class="btn" onclick="closeModal()">取消</button>
                <button type="button" class="btn btn-primary" onclick="saveRow('${id}')">保存</button>
            </div>`;
            

            // 普通字段回显
            if (id) {
                fetch(`/api/admin/list/${currentTab}?kw=${id}&size=1`)
                    .then(r => r.json())
                    .then(d => {
                        const row = d.rows[0];
                        filtered.forEach(c => {
                            const inp = document.getElementById(`col-${engNameMap[c]||c}`);
                            if (inp) inp.value = row[c] || '';
                        });
                    });
            }
        });
}

function closeModal() { document.getElementById('editModal').style.display = 'none'; }

async function saveRow(id) {
    const data = {};

    /* ===== 1. 当前表决定映射 ===== */
    const map = {   // 中文列名 -> 英文字段
        student: {
            '学号': 'id',
            '姓名': 'student_name',
            '班级': 'class',
            '密码': 'pwd'
        },
        teacher: {
            '职工号': 'id',
            '姓名': 't_name',
            '电话': 'tel',
            '邮箱': 'email',
            '密码': 'pwd',
            '所授课程': 'course_ids'
        },
        course: {
            '课程代码': 'course_id',
            '课程名称': 'course_name'
        }
    }[currentTab] || {};

    /* ===== 2. 收集表单 ===== */
    document.querySelectorAll('#editForm input, #editForm select').forEach(el => {
        if (!el.id.startsWith('col-')) return;
        const zhKey = (el.placeholder || '').trim() ||   
                      (el.parentElement.querySelector('label')?.textContent || '').trim(); 
        const engKey = map[zhKey] || el.id.replace('col-', ''); 
        if (!engKey) return;

        if (engKey === 'course_ids') {           // 教师多选课程
            data[engKey] = Array.from(el.selectedOptions).map(o => o.value).join(',');
        } else {
            data[engKey] = el.value.trim();
        }
    });

    const url = id ? `/api/admin/update/${currentTab}/${id}` : `/api/admin/add/${currentTab}`;
    const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    const ret = await res.json();
    if (ret.ok) {
        closeModal();
        loadTable();
    } else {
        alert(ret.msg || '保存失败');
    }
}

