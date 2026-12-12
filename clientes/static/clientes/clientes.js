// Mejoras en el navegador. La validación definitiva la hace el servidor (forms.py).
{
  const limpiar = v => v.replace(/[^0-9kK]/g, '').toUpperCase();
  const dv = n => { let s = 0, m = 2; for (let i = n.length - 1; i >= 0; i--) { s += +n[i] * m; m = m === 7 ? 2 : m + 1 } const r = 11 - (s % 11); return r === 11 ? '0' : r === 10 ? 'K' : String(r) };
  const formatear = v => { const c = limpiar(v).slice(0, 9); if (c.length < 2) return c; return c.slice(0, -1).replace(/\B(?=(\d{3})+(?!\d))/g, '.') + '-' + c.slice(-1) };
  const errorRut = v => { const c = limpiar(v); if (!c) return 'Ingrese el RUT.'; if (!/^\d{7,8}[0-9K]$/.test(c)) return 'Formato no válido. Ej.: 12.345.678-5'; if (dv(c.slice(0, -1)) !== c.slice(-1)) return 'Dígito verificador incorrecto.'; return '' };

  const rut = document.querySelector('[data-rut]');
  if (rut) {
    const msg = document.getElementById('m-rut');
    const marcar = () => { const e = errorRut(rut.value); msg.textContent = e; rut.setAttribute('aria-invalid', e ? 'true' : 'false'); return !e };
    rut.addEventListener('input', () => { const fin = rut.selectionStart === rut.value.length; rut.value = formatear(rut.value); if (fin) rut.setSelectionRange(rut.value.length, rut.value.length); if (rut.getAttribute('aria-invalid') === 'true') marcar() });
    rut.addEventListener('blur', () => { if (rut.value) marcar() });
    rut.form.addEventListener('submit', e => { if (!marcar()) { e.preventDefault(); rut.focus() } });
  }

  // Eliminar pide un segundo clic para confirmar.
  document.querySelectorAll('.del-form').forEach(f => f.addEventListener('submit', e => {
    const b = f.querySelector('button');
    if (b.dataset.seguro) return;
    e.preventDefault(); b.dataset.seguro = '1'; b.textContent = '¿Confirmar?';
    setTimeout(() => { delete b.dataset.seguro; b.textContent = 'Eliminar' }, 3000);
  }));

  // Etiquetas de columna para la vista móvil.
  document.querySelectorAll('.stack').forEach(t => { const h = [...t.tHead.rows[0].cells].map(c => c.textContent); t.querySelectorAll('tbody td').forEach(td => { if (td.colSpan === 1) td.dataset.l = h[td.cellIndex] || '' }) });

  document.querySelectorAll('.toast').forEach(t => setTimeout(() => t.classList.add('off'), 2500));
}
