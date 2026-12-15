
document.addEventListener('DOMContentLoaded', () => {
    const board = document.getElementById('kanban-board');

    if (!board) return;

    const feedback = document.getElementById('kanban-feedback');

    const csrfToken = document.querySelector(
        '#kanban-csrf input[name="csrfmiddlewaretoken"]'
    ).value;

    const currency = new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });

    let draggedCard = null;

    function showFeedback(message, type) {
        feedback.textContent = message;
        feedback.dataset.type = type;
        feedback.hidden = false;
    }

    function formatMoney(cents) {
        return currency.format(cents / 100);
    }

    function getValue(card) {
        return Math.round(Number(card.dataset.value) * 100);
    }

    function clearDropZones() {
        board.querySelectorAll('.kanban-column-body')
            .forEach(zone => {
                zone.classList.remove('drag-over');
            });
    }

    function updateMetrics() {
        const columns = board.querySelectorAll('.kanban-column');

        let totalCount = 0;
        let activeCount = 0;
        let activeValue = 0;
        let wonCount = 0;
        let wonValue = 0;

        columns.forEach(column => {
            const stage = column.dataset.stage;

            const cards = column.querySelectorAll('.kanban-card');

            const count = cards.length;

            const value = Array.from(cards).reduce(
                (total, card) => total + getValue(card),
                0
            );

            column.querySelector(
                '.kanban-column-count'
            ).textContent = count;

            column.querySelector(
                '.kanban-column-value'
            ).textContent = formatMoney(value);

            column.querySelector(
                '.kanban-empty'
            ).hidden = count !== 0;

            totalCount += count;

            if (stage !== 'won' && stage !== 'lost') {
                activeCount += count;
                activeValue += value;
            }

            if (stage === 'won') {
                wonCount += count;
                wonValue += value;
            }
        });

        document.getElementById(
            'kanban-total-count'
        ).textContent = totalCount;

        document.getElementById(
            'kanban-active-count'
        ).textContent = activeCount;

        document.getElementById(
            'kanban-active-value'
        ).textContent = formatMoney(activeValue);

        document.getElementById(
            'kanban-won-value'
        ).textContent = formatMoney(wonValue);

        document.getElementById(
            'kanban-won-count'
        ).textContent = `${wonCount} won opportunities`;
    }

    async function moveCard(card, newStatus) {
        const oldStatus = card.dataset.status;

        const selector = card.querySelector(
            '.kanban-stage-selector'
        );

        const targetColumn = Array.from(
            board.querySelectorAll('.kanban-column-body')
        ).find(zone => zone.dataset.dropZone === newStatus);

        if (card.dataset.saving === 'true') return;

        if (!targetColumn || oldStatus === newStatus) {
            selector.value = oldStatus;
            return;
        }

        card.dataset.saving = 'true';
        card.classList.add('saving');
        card.draggable = false;
        selector.disabled = true;

        showFeedback('Saving sales stage...', 'info');

        try {
            const response = await fetch(card.dataset.updateUrl, {
                method: 'POST',
                credentials: 'same-origin',
                redirect: 'error',

                headers: {
                    'X-CSRFToken': csrfToken,
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Accept': 'application/json'
                },

                body: new URLSearchParams({
                    status: newStatus
                })
            });

            if (!response.headers.get('content-type')
                ?.includes('application/json')) {
                throw new Error('Unable to verify the update. Refresh the page.');
            }

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.message || 'Unable to update the sales stage.'
                );
            }

            const emptyState = targetColumn.querySelector(
                '.kanban-empty'
            );

            targetColumn.insertBefore(card, emptyState);

            card.dataset.status = data.status;
            selector.value = data.status;

            updateMetrics();

            showFeedback(
                data.message,
                'success'
            );

        } catch (error) {
            selector.value = oldStatus;

            showFeedback(
                `${error.message} Refresh to verify the saved status.`,
                'error'
            );

        } finally {
            card.dataset.saving = 'false';
            card.classList.remove('saving');
            card.draggable = true;
            selector.disabled = false;
        }
    }

    board.querySelectorAll('.kanban-card').forEach(card => {
        const selector = card.querySelector(
            '.kanban-stage-selector'
        );

        card.addEventListener('dragstart', event => {
            if (card.dataset.saving === 'true') {
                event.preventDefault();
                return;
            }

            draggedCard = card;

            event.dataTransfer.effectAllowed = 'move';

            event.dataTransfer.setData(
                'text/plain',
                card.dataset.leadId
            );

            card.classList.add('dragging');
        });

        card.addEventListener('dragend', () => {
            card.classList.remove('dragging');

            draggedCard = null;

            clearDropZones();
        });

        selector.addEventListener('change', () => {
            moveCard(card, selector.value);
        });
    });

    board.querySelectorAll('.kanban-column-body')
        .forEach(zone => {

            zone.addEventListener('dragover', event => {
                if (!draggedCard) return;

                event.preventDefault();

                event.dataTransfer.dropEffect = 'move';

                clearDropZones();

                zone.classList.add('drag-over');
            });

            zone.addEventListener('dragleave', event => {
                if (!zone.contains(event.relatedTarget)) {
                    zone.classList.remove('drag-over');
                }
            });

            zone.addEventListener('drop', event => {
                event.preventDefault();

                const card = draggedCard;

                clearDropZones();

                if (!card) return;

                card.classList.remove('dragging');

                draggedCard = null;

                moveCard(card, zone.dataset.dropZone);
            });
        });

    board.querySelectorAll('.kanban-card-value')
        .forEach(element => {
            element.textContent = formatMoney(
                getValue(element.closest('.kanban-card'))
            );
        });

    updateMetrics();
});
