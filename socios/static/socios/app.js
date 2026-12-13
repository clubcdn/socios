// Mejoras en el navegador. Toda la validación definitiva la hace el servidor.
{
  const limpiar = v => v.replace(/[^0-9kK]/g, '').toUpperCase();
  const dv = n => { let s = 0, m = 2; for (let i = n.length - 1; i >= 0; i--) { s += +n[i] * m; m = m === 7 ? 2 : m + 1 } const r = 11 - (s % 11); return r === 11 ? '0' : r === 10 ? 'K' : String(r) };
  const formatear = v => { const c = limpiar(v).slice(0, 9); if (c.length < 2) return c; return c.slice(0, -1).replace(/\B(?=(\d{3})+(?!\d))/g, '.') + '-' + c.slice(-1) };
  const errorRut = v => { const c = limpiar(v); if (!c) return ''; if (!/^\d{7,8}[0-9K]$/.test(c)) return 'Formato no válido. Ej.: 12.345.678-5'; if (dv(c.slice(0, -1)) !== c.slice(-1)) return 'Dígito verificador incorrecto.'; return '' };

  const activarRut = raiz => raiz.querySelectorAll('[data-rut]').forEach(el => {
    const msg = el.closest('.campo')?.querySelector('.msg');
    const marcar = () => { const e = errorRut(el.value); if (msg) msg.textContent = e; el.setAttribute('aria-invalid', e ? 'true' : 'false') };
    el.addEventListener('input', () => { const fin = el.selectionStart === el.value.length; el.value = formatear(el.value); if (fin) el.setSelectionRange(el.value.length, el.value.length); if (el.getAttribute('aria-invalid') === 'true') marcar() });
    el.addEventListener('blur', () => { if (el.value) marcar() });
  });
  activarRut(document);

  // Cónyuge: mostrar los campos solo si se incluye.
  const inc = document.querySelector('[data-toggle=conyuge]'), cony = document.getElementById('conyuge');
  if (inc && cony) { const ver = () => { cony.hidden = !inc.checked }; inc.addEventListener('change', ver); ver() }

  // Hijos: agregar y quitar filas del formset.
  const hijos = document.getElementById('hijos'), tpl = document.getElementById('hijo-vacio'), total = document.getElementById('id_hijos-TOTAL_FORMS');
  if (hijos && tpl && total) {
    document.getElementById('agregar-hijo').addEventListener('click', () => {
      const n = +total.value;
      if (n >= +document.getElementById('id_hijos-MAX_NUM_FORMS').value) return;
      const div = document.createElement('div'); div.innerHTML = tpl.innerHTML.replace(/__prefix__/g, n);
      const fila = div.firstElementChild; hijos.append(fila); total.value = n + 1; activarRut(fila); fila.querySelector('input')?.focus();
    });
    hijos.addEventListener('click', e => {
      const b = e.target.closest('.quitar'); if (!b) return;
      const fila = b.closest('.hijo');
      // Un hijo ya guardado se marca para eliminar; una fila nueva se vacía (el servidor ignora filas sin datos).
      const borrar = fila.querySelector('input[name$="-DELETE"]'), id = fila.querySelector('input[name$="-id"]');
      if (borrar && id && id.value) borrar.checked = true;
      else fila.querySelectorAll('input:not([type=hidden])').forEach(i => { if (i.type === 'checkbox') i.checked = false; else i.value = '' });
      fila.hidden = true;
    });
  }

  // Etiquetas de columna para la vista móvil.
  document.querySelectorAll('.stack').forEach(t => { const h = [...t.tHead.rows[0].cells].map(c => c.textContent); t.querySelectorAll('tbody td').forEach(td => { if (td.colSpan === 1) td.dataset.l = h[td.cellIndex] || '' }) });
}
