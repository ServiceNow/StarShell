// Copy BibTeX
function copyBibTeX() {
  const code = document.getElementById('bibtex-code').textContent;
  const btn = document.querySelector('.copy-bibtex-btn');
  navigator.clipboard.writeText(code).then(() => {
    btn.classList.add('copied');
    btn.querySelector('.copy-text').textContent = 'Copied!';
    setTimeout(() => {
      btn.classList.remove('copied');
      btn.querySelector('.copy-text').textContent = 'Copy';
    }, 2000);
  });
}

// Scroll to top
document.addEventListener('DOMContentLoaded', () => {
  const scrollBtn = document.querySelector('.scroll-to-top');
  if (scrollBtn) {
    window.addEventListener('scroll', () => {
      scrollBtn.classList.toggle('visible', window.scrollY > 300);
    });
    scrollBtn.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  // Autoplay video when visible
  const video = document.querySelector('.publication-video video');
  if (video) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          video.play();
        } else {
          video.pause();
        }
      });
    }, { threshold: 0.5 });
    observer.observe(video);
  }
});
