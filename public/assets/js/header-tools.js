const headerExportMenu = document.querySelector('.header-export');
if (headerExportMenu) {
  document.addEventListener('click', (event) => {
    if (headerExportMenu.open && !headerExportMenu.contains(event.target)) {
      headerExportMenu.open = false;
    }
  });
  headerExportMenu.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && headerExportMenu.open) {
      event.preventDefault();
      headerExportMenu.open = false;
      headerExportMenu.querySelector('summary').focus();
    }
  });
}

document.querySelectorAll('[data-page-print]').forEach((button) => {
  button.addEventListener('click', () => window.print());
});
