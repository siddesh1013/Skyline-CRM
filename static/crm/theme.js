const systemTheme = window.matchMedia(
    '(prefers-color-scheme: dark)'
);

function getThemePreference() {
    return localStorage.getItem('skyline-theme') || 'system';
}

function applyTheme(preference) {
    const theme = preference === 'system'
        ? (systemTheme.matches ? 'dark' : 'light')
        : preference;

    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('data-bs-theme', theme);
}

function setTheme(preference) {
    localStorage.setItem('skyline-theme', preference);
    applyTheme(preference);
}

systemTheme.addEventListener('change', () => {
    if (getThemePreference() === 'system') {
        applyTheme('system');
    }
});

applyTheme(getThemePreference());
