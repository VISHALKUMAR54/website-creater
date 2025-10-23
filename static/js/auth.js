const API_URL = window.location.origin;

const loginTab = document.getElementById('loginTab');
const signupTab = document.getElementById('signupTab');
const loginForm = document.getElementById('loginForm');
const signupForm = document.getElementById('signupForm');
const loginFormElement = document.getElementById('loginFormElement');
const signupFormElement = document.getElementById('signupFormElement');
const messageDiv = document.getElementById('message');

loginTab.addEventListener('click', () => {
    loginTab.classList.add('active-tab', 'bg-white', 'bg-opacity-20');
    signupTab.classList.remove('active-tab', 'bg-white', 'bg-opacity-20');
    loginForm.classList.remove('hidden');
    signupForm.classList.add('hidden');
});

signupTab.addEventListener('click', () => {
    signupTab.classList.add('active-tab', 'bg-white', 'bg-opacity-20');
    loginTab.classList.remove('active-tab', 'bg-white', 'bg-opacity-20');
    signupForm.classList.remove('hidden');
    loginForm.classList.add('hidden');
});

function showMessage(message, isError = false) {
    messageDiv.classList.remove('hidden');
    const p = messageDiv.querySelector('p');
    p.textContent = message;
    p.className = `text-center text-sm ${isError ? 'text-red-300' : 'text-green-300'}`;
    setTimeout(() => messageDiv.classList.add('hidden'), 5000);
}

loginFormElement.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('loginEmail').value;
    const password = document.getElementById('loginPassword').value;

    try {
        const response = await fetch(`${API_URL}/api/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });

        const data = await response.json();

        if (response.ok) {
            localStorage.setItem('token', data.token);
            localStorage.setItem('user', JSON.stringify(data.user));
            showMessage('Login successful! Redirecting...');
            setTimeout(() => window.location.href = '/chat', 1500);
        } else {
            showMessage(data.message, true);
        }
    } catch (error) {
        showMessage('Network error. Please try again.', true);
    }
});

signupFormElement.addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('signupUsername').value;
    const email = document.getElementById('signupEmail').value;
    const password = document.getElementById('signupPassword').value;

    try {
        const response = await fetch(`${API_URL}/api/signup`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, email, password })
        });

        const data = await response.json();

        if (response.ok) {
            localStorage.setItem('token', data.token);
            localStorage.setItem('user', JSON.stringify(data.user));
            showMessage('Account created! Redirecting...');
            setTimeout(() => window.location.href = '/chat', 1500);
        } else {
            showMessage(data.message, true);
        }
    } catch (error) {
        showMessage('Network error. Please try again.', true);
    }
});

loginTab.classList.add('bg-white', 'bg-opacity-20');
