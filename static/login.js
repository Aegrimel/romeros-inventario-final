const formulario = document.getElementById('form-login');
if (sessionStorage.getItem('romeros_token')) {
    window.location.replace('/panel');
}
formulario.addEventListener('submit', async evento => {
    evento.preventDefault();
    const boton = document.getElementById('entrar');
    const mensaje = document.getElementById('mensaje-login');
    boton.disabled = true;
    mensaje.textContent = '';
    try {
        const respuesta = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                usuario: document.getElementById('usuario').value,
                contrasena: document.getElementById('contrasena').value
            })
        });
        const datos = await respuesta.json();
        if (!respuesta.ok) throw new Error(datos.detail || 'No se pudo iniciar sesión');
        if (!datos.access_token) {
    throw new Error('El servidor no devolvió un token de acceso');
}

const token = datos.access_token;

const prueba = await fetch('/api/yo', {
    headers: {
        'Authorization': 'Bearer ' + token
    }
});

if (!prueba.ok) {
    throw new Error('No se pudo validar la sesión con el servidor');
}

sessionStorage.setItem('romeros_token', token);
window.location.replace('/panel?v=apf3-3');
    } catch (error) {
        mensaje.textContent = error.message;
        boton.disabled = false;
    }
});
