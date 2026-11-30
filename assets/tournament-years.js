/* The range control steps by edition; labels and accessible values use years. */
window.dccFunctions = window.dccFunctions || {};
window.dccFunctions.tournamentYear = function (index) {
    const container = document.getElementById('year-filter-container');
    if (!container) return String(index);
    const years = JSON.parse(container.dataset.tournamentYears || '[]');
    return String(years[Math.round(Number(index))] ?? index);
};

(function () {
    function attach() {
        const range = document.getElementById('year-range');
        if (!range) return false;
        function describeThumbs() {
            range.querySelectorAll('[role="slider"]').forEach(function (thumb) {
                thumb.setAttribute('aria-valuetext', window.dccFunctions.tournamentYear(thumb.getAttribute('aria-valuenow')));
            });
        }
        describeThumbs();
        new MutationObserver(describeThumbs).observe(range, {
            subtree: true, childList: true, attributes: true, attributeFilter: ['aria-valuenow']
        });
        return true;
    }
    function start() {
        if (attach()) return;
        const observer = new MutationObserver(function () {
            if (attach()) observer.disconnect();
        });
        observer.observe(document.body, { childList: true, subtree: true });
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
    else start();
})();
