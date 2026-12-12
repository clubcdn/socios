from django.contrib import messages
from django.db.models import Q, Value
from django.db.models.functions import Replace
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CIUDADES, ClienteForm
from .models import Cliente
from .rut import limpiar


def _contexto(request, form, editando=None):
    q = request.GET.get("q", "").strip()
    clientes = Cliente.objects.all()
    if q:
        filtro = Q(nombre__icontains=q) | Q(direccion__icontains=q) | Q(ciudad__icontains=q)
        q_rut = limpiar(q)
        if q_rut:
            # Compara contra el RUT sin guion, así "12.345.678-5" y "123456785" encuentran lo mismo.
            clientes = clientes.annotate(rut_plano=Replace("rut", Value("-"), Value("")))
            filtro |= Q(rut_plano__icontains=q_rut)
        clientes = clientes.filter(filtro)
    return {
        "form": form,
        "editando": editando,
        "clientes": clientes,
        "total": Cliente.objects.count(),
        "q": q,
        "ciudades": CIUDADES,
    }


def lista_y_alta(request):
    if request.method == "POST":
        form = ClienteForm(request.POST)
        if form.is_valid():
            cliente = form.save()
            messages.success(request, f"Cliente guardado: {cliente.nombre}")
            return redirect("clientes:lista")
    else:
        form = ClienteForm()
    return render(request, "clientes/clientes.html", _contexto(request, form))


def editar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    if request.method == "POST":
        form = ClienteForm(request.POST, instance=cliente)
        if form.is_valid():
            form.save()
            messages.success(request, f"Cliente actualizado: {cliente.nombre}")
            return redirect("clientes:lista")
    else:
        form = ClienteForm(instance=cliente)
    return render(request, "clientes/clientes.html", _contexto(request, form, editando=cliente))


@require_POST
def eliminar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    nombre = cliente.nombre
    cliente.delete()
    messages.success(request, f"Cliente eliminado: {nombre}")
    return redirect("clientes:lista")
