function loadWhatsAppInboxCSS() {
    return new Promise((resolve, reject) => {
        const cssId = 'whatsapp-inbox-custom-css';
        const cssUrl =
            '/assets/whatsapp_inbox/css/whatsapp_inbox.css?v=' +
            Date.now();

        const existingLink = document.getElementById(cssId);

        if (existingLink) {
            existingLink.remove();
        }

        const link = document.createElement('link');

        link.id = cssId;
        link.rel = 'stylesheet';
        link.type = 'text/css';
        link.href = cssUrl;

        link.onload = resolve;
        link.onerror = function() {
            console.error('Could not load WhatsApp Inbox CSS:', cssUrl);
            reject(new Error('WhatsApp Inbox CSS failed to load'));
        };

        document.head.appendChild(link);
    });
}


frappe.pages['wa-inbox'].on_page_load = async function(wrapper) {
    document.body.classList.add('wa-inbox-active');

    try {
        await loadWhatsAppInboxCSS();
    } catch (error) {
        frappe.msgprint({
            title: __('CSS Loading Error'),
            message: __(
                'WhatsApp Inbox stylesheet could not be loaded. Rebuild the app assets.'
            ),
            indicator: 'red'
        });
    }
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: 'WhatsApp Inbox',
        single_column: true
    });

    page.main.html(`
        <div class="wa-page">
            <div class="wa-page-title-row">
                <div>
                    <h1 class="wa-page-title">WhatsApp Inbox</h1>
                    <p class="wa-page-description">
                        Manage customer conversations and CRM links
                    </p>
                </div>
            </div>

            <div
                id="wa-provider-status"
                class="wa-provider-status is-checking"
                role="status"
            >
                Checking Meta WhatsApp connection…
            </div>

            <div class="wa-wrap">

                <aside class="wa-sidebar">
                    <div class="wa-sidebar-head">
                        <div class="wa-sidebar-top">
                            <div>
                                <div class="wa-sidebar-title">Conversations</div>
                                <div id="wa-conversation-count" class="wa-sidebar-count">
                                    Loading...
                                </div>
                            </div>

                            <button id="wa-mark-all-read"
                                class="wa-icon-btn"
                                title="Mark all as read">
                                ✓
                            </button>
                        </div>

                        <div class="wa-search">
                            <span class="wa-search-icon">⌕</span>
                            <input
                                id="wa-search-input"
                                placeholder="Search by phone or CRM name"
                                autocomplete="off"
                            >
                        </div>

                        <div class="wa-filters">
                            <button class="wa-filter active" data-filter="All">
                                All
                            </button>
                            <button class="wa-filter" data-filter="Open">
                                Open
                            </button>
                            <button class="wa-filter" data-filter="Closed">
                                Closed
                            </button>
                            <button class="wa-filter" data-filter="Unread">
                                Unread
                            </button>
                        </div>
                    </div>

                    <div id="conv-list" class="wa-list">
                        <div class="wa-loading-list">
                            <div class="wa-spinner"></div>
                            <span>Loading conversations...</span>
                        </div>
                    </div>
                </aside>

                <main class="wa-chat">
                    <div id="chat-header" class="wa-chat-header">
                        <div class="wa-chat-placeholder">
                            Select a conversation
                        </div>
                    </div>

                    <div id="chat-messages" class="wa-messages">
                        <div class="wa-empty-chat">
                            <div class="wa-empty-icon">💬</div>
                            <div class="wa-empty-title">Your WhatsApp Inbox</div>
                            <div class="wa-empty-text">
                                Select a conversation to view messages and reply.
                            </div>
                        </div>
                    </div>

                    <div class="wa-input-bar">
                        <input
                            id="chat-input"
                            type="text"
                            placeholder="Select a conversation first..."
                            maxlength="4096"
                            disabled
                        >

                        <button
                            id="send-btn"
                            class="wa-send"
                            title="Send message"
                            disabled
                        >
                            ➤
                        </button>
                    </div>
                </main>

            </div>
        </div>
    `);

    let currentConversation = null;

    const inboxUrlParams = new URLSearchParams(
        window.location.search
    );

    let requestedConversation =
        inboxUrlParams.get('conversation');
    let currentConversationData = null;
    let allConversations = [];
    let currentFilter = 'All';
    let currentSearch = '';
    let isSending = false;
    let providerReady = null;
    let providerStatus = null;
    let refreshTimer = null;
    const canManageInbox = (frappe.user_roles || []).some(
        role => ['System Manager', 'Sales Manager'].includes(role)
    );

    const AVATAR_COLORS = [
        '#128c7e',
        '#25d366',
        '#34b7f1',
        '#7e57c2',
        '#ef5350',
        '#f0a429',
        '#26a69a'
    ];

    function escapeHtml(value) {
        return frappe.utils.escape_html(String(value || ''));
    }

    function initials(value) {
        return String(value || '?').slice(-2);
    }

    function avatarColor(value) {
        const text = String(value || '');
        let hash = 0;

        for (let index = 0; index < text.length; index++) {
            hash = text.charCodeAt(index) + ((hash << 5) - hash);
        }

        return AVATAR_COLORS[Math.abs(hash) % AVATAR_COLORS.length];
    }

    function extractErrorMessage(error, fallback) {
        return (
            error?.message ||
            error?.exc_type ||
            error?._server_messages ||
            fallback
        );
    }

    function renderProviderStatus(status) {
        providerStatus = status || {};
        const verifiedReady = providerStatus.ready === true;
        const retryable = providerStatus.retryable === true;
        providerReady = verifiedReady || retryable;

        const statusElement = $('#wa-provider-status');
        statusElement.removeClass(
            'is-checking is-ready is-warning is-error'
        );

        if (verifiedReady) {
            const account = providerStatus.verified_name
                ? ` · ${providerStatus.verified_name}`
                : '';

            statusElement
                .addClass('is-ready')
                .text(`Meta WhatsApp connected${account}`);
        } else {
            statusElement
                .addClass(retryable ? 'is-warning' : 'is-error')
                .text(
                    providerStatus.message ||
                    'Meta WhatsApp is not ready.'
                );
        }

        updateComposerState();
    }

    function loadProviderStatus() {
        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.get_whatsapp_configuration_status',
            callback(response) {
                renderProviderStatus(response.message || {});
            },
            error(error) {
                renderProviderStatus({
                    ready: false,
                    retryable: true,
                    message: extractErrorMessage(
                        error,
                        'Could not verify the Meta WhatsApp connection.'
                    )
                });
            }
        });
    }

    function updateComposerState() {
        const hasConversation = Boolean(
            currentConversation && currentConversationData
        );
        const isClosed = currentConversationData?.status === 'Closed';
        const enabled =
            hasConversation &&
            providerReady === true &&
            !isClosed &&
            !isSending;

        let placeholder = 'Select a conversation first...';

        if (hasConversation && isClosed) {
            placeholder = 'Reopen this conversation to reply';
        } else if (hasConversation && providerReady !== true) {
            placeholder = 'Meta WhatsApp connection is unavailable';
        } else if (hasConversation) {
            placeholder = 'Type a message...';
        }

        $('#chat-input')
            .prop('disabled', !enabled)
            .attr('placeholder', placeholder);
        $('#send-btn').prop('disabled', !enabled);
    }

    function parseDate(timestamp) {
        if (!timestamp) return null;

        const date = new Date(String(timestamp).replace(' ', 'T'));
        return Number.isNaN(date.getTime()) ? null : date;
    }

    function formatTime(timestamp) {
        const date = parseDate(timestamp);

        if (!date) return '';

        return date.toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    function formatListTime(timestamp) {
        const date = parseDate(timestamp);

        if (!date) return '';

        const today = new Date();
        const isToday = date.toDateString() === today.toDateString();

        if (isToday) {
            return formatTime(timestamp);
        }

        return date.toLocaleDateString([], {
            day: '2-digit',
            month: 'short'
        });
    }

    function formatDate(timestamp) {
        const date = parseDate(timestamp);

        if (!date) return '';

        const today = new Date();
        const yesterday = new Date();
        yesterday.setDate(today.getDate() - 1);

        if (date.toDateString() === today.toDateString()) {
            return 'Today';
        }

        if (date.toDateString() === yesterday.toDateString()) {
            return 'Yesterday';
        }

        return date.toLocaleDateString([], {
            day: 'numeric',
            month: 'short',
            year: 'numeric'
        });
    }

    function getDisplayName(conversation) {
        return (
            conversation.deal_name ||
            conversation.lead_name ||
            conversation.contact_phone ||
            'Unknown contact'
        );
    }

    function filterConversations() {
        const query = currentSearch.trim().toLowerCase();

        return allConversations.filter(conversation => {
            const matchesSearch = [
                conversation.contact_phone,
                conversation.lead_name,
                conversation.deal_name,
                conversation.status
            ].some(value =>
                String(value || '').toLowerCase().includes(query)
            );

            if (!matchesSearch) return false;

            if (currentFilter === 'Open') {
                return conversation.status !== 'Closed';
            }

            if (currentFilter === 'Closed') {
                return conversation.status === 'Closed';
            }

            if (currentFilter === 'Unread') {
                return Number(conversation.unread_count || 0) > 0;
            }

            return true;
        });
    }

    function updateConversationCount() {
        const unreadTotal = allConversations.reduce(
            (total, conversation) =>
                total + Number(conversation.unread_count || 0),
            0
        );

        const text = unreadTotal
            ? `${allConversations.length} chats · ${unreadTotal} unread`
            : `${allConversations.length} chats`;

        $('#wa-conversation-count').text(text);
    }

    function renderList() {
        const list = filterConversations();

        updateConversationCount();

        if (!list.length) {
            $('#conv-list').html(`
                <div class="wa-empty-list">
                    <div class="wa-empty-list-icon">⌕</div>
                    <div class="wa-empty-list-title">
                        No conversations found
                    </div>
                    <div class="wa-empty-list-text">
                        Try changing your search or filter.
                    </div>
                </div>
            `);
            return;
        }

        const html = list.map(conversation => {
            const displayName = getDisplayName(conversation);
            const phone = conversation.contact_phone || '';
            const isActive = conversation.name === currentConversation;
            const unread = Number(conversation.unread_count || 0);
            const isClosed = conversation.status === 'Closed';

            let context = '';

            if (conversation.linked_deal) {
                context = `
                    <span class="wa-context-deal">
                        Deal
                    </span>
                `;
            } else if (conversation.linked_lead) {
                context = `
                    <span class="wa-context-link">
                        Lead
                    </span>
                `;
            } else {
                context = `
                    <span class="wa-context-unlinked">
                        Unlinked
                    </span>
                `;
            }

            return `
                <button
                    class="wa-item ${isActive ? 'active' : ''}"
                    data-name="${escapeHtml(conversation.name)}"
                    type="button"
                >
                    <div
                        class="wa-avatar"
                        style="background:${avatarColor(phone)}"
                    >
                        ${escapeHtml(initials(phone))}
                    </div>

                    <div class="wa-item-body">
                        <div class="wa-item-first-line">
                            <div class="wa-item-name">
                                ${escapeHtml(displayName)}
                            </div>

                            <div class="wa-item-time">
                                ${escapeHtml(
                                    formatListTime(
                                        conversation.last_message_at
                                    )
                                )}
                            </div>
                        </div>

                        <div class="wa-item-second-line">
                            <div class="wa-item-phone">
                                ${escapeHtml(phone)}
                            </div>

                            ${unread > 0
                                ? `<span class="wa-badge">${unread}</span>`
                                : ''
                            }
                        </div>

                        <div class="wa-item-third-line">
                            ${context}

                            ${isClosed
                                ? `<span class="wa-status-closed">Closed</span>`
                                : ''
                            }
                        </div>
                    </div>
                </button>
            `;
        }).join('');

        $('#conv-list').html(html);


        if (requestedConversation) {

            const item = $('#conv-list').find(
                '.wa-item[data-name="' + requestedConversation + '"]'
            );

            if(item.length){
                const targetConversation = requestedConversation;
                requestedConversation = null;
                openConversation(targetConversation);
            }
        }
    }

    function renderHeaderLoading(conversation) {
        const phone = conversation.contact_phone || '';
        const displayName = getDisplayName(conversation);

        $('#chat-header').html(`
            <div class="wa-chat-header-left">
                <button
                    id="wa-mobile-back"
                    class="wa-mobile-back"
                    type="button"
                    title="Back to conversations"
                >
                    ‹
                </button>

                <div
                    class="wa-avatar wa-header-avatar"
                    style="background:${avatarColor(phone)}"
                >
                    ${escapeHtml(initials(phone))}
                </div>

                <div class="wa-header-content">
                    <div class="wa-chat-title">
                        ${escapeHtml(displayName)}
                    </div>

                    <div id="chat-context" class="wa-chat-sub">
                        Loading CRM information...
                    </div>
                </div>
            </div>

            <div class="wa-header-actions">
                <button
                    id="link-crm-btn"
                    class="wa-action-btn"
                    type="button"
                >
                    Link CRM
                </button>

                <button
                    id="conversation-menu-btn"
                    class="wa-menu-btn"
                    type="button"
                    title="Conversation actions"
                >
                    ⋮
                </button>

                <div id="conversation-menu" class="wa-menu">
                    <button data-action="toggle-status">
                        ${
                            conversation.status === 'Closed'
                                ? 'Reopen conversation'
                                : 'Close conversation'
                        }
                    </button>

                    <button data-action="unlink">
                        Remove CRM link
                    </button>

                    <button data-action="create-lead">
                        Create CRM Lead
                    </button>

                    <button data-action="create-deal">
                        Create CRM Deal
                    </button>

                    ${canManageInbox ? `
                        <button
                            data-action="delete"
                            class="danger"
                        >
                            Delete conversation
                        </button>
                    ` : ''}
                </div>
            </div>
        `);
    }

    function loadConversationContext(conversation) {
        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.get_conversation_context',
            args: {
                conversation: conversation.name
            },
            callback(response) {

                const context = response.message || {};
                let contextHtml =
                    '<span class="wa-unlinked-text">Not linked to CRM</span>';

                if (context.linked_deal) {
                    const dealName =
                        context.deal_name || context.linked_deal;
                    const dealStatus = context.deal_status
                        ? `<span class="wa-crm-status">${escapeHtml(
                            context.deal_status
                        )}</span>`
                        : '';

                    contextHtml = `
                        <a
                            class="wa-crm-link"
                            href="/crm/deals/${encodeURIComponent(
                                context.linked_deal
                            )}"
                            target="_blank"
                        >
                            ${escapeHtml(dealName)}
                        </a>
                        ${dealStatus}
                    `;

                    $('#link-crm-btn').text('Change Link');
                } else if (context.linked_lead) {
                    const leadName =
                        context.lead_name || context.linked_lead;
                    const leadStatus = context.lead_status
                        ? `<span class="wa-crm-status">${escapeHtml(
                            context.lead_status
                        )}</span>`
                        : '';

                    contextHtml = `
                        <a
                            class="wa-crm-link"
                            href="/crm/leads/${encodeURIComponent(
                                context.linked_lead
                            )}"
                            target="_blank"
                        >
                            ${escapeHtml(leadName)}
                        </a>
                        ${leadStatus}
                    `;

                    $('#link-crm-btn').text('Change Link');
                } else {
                    $('#link-crm-btn').text('Link CRM');
                }

                $('#chat-context').html(contextHtml);
            }
        });
    }

    function renderMessages(messages) {
        if (!messages.length) {
            $('#chat-messages').html(`
                <div class="wa-empty-chat">
                    <div class="wa-empty-icon">💬</div>
                    <div class="wa-empty-title">No messages yet</div>
                    <div class="wa-empty-text">
                        Start the conversation by sending a message.
                    </div>
                </div>
            `);
            return;
        }

        let lastDate = null;
        let html = '';

        messages.forEach(message => {
            const outgoing = message.direction === 'Outgoing';
            const dateLabel = formatDate(message.timestamp);

            if (dateLabel !== lastDate) {
                html += `
                    <div class="wa-date-sep">
                        <span>${escapeHtml(dateLabel)}</span>
                    </div>
                `;
                lastDate = dateLabel;
            }

            html += `
                <div class="wa-bubble-row ${outgoing ? 'outgoing' : ''}">
                    <div class="wa-bubble ${outgoing ? 'wa-outgoing' : 'wa-incoming'}">
                        <div class="wa-message-text">${escapeHtml(message.message_text || '')}</div>

                        <div class="wa-bubble-meta">
                            <span class="wa-bubble-time">
                                ${escapeHtml(formatTime(message.timestamp))}
                            </span>

                            ${outgoing
                                ? '<span class="wa-tick-sent">✓</span>'
                                : ''
                            }
                        </div>
                    </div>
                </div>
            `;
        });

        $('#chat-messages').html(html);

        const messageContainer = $('#chat-messages')[0];

        if (messageContainer) {
            messageContainer.scrollTop =
                messageContainer.scrollHeight;
        }
    }

    function loadMessages(conversationName, showLoader = false) {

        if (showLoader) {
            $('#chat-messages').html(`
                <div class="wa-chat-loading">
                    <div class="wa-spinner"></div>
                    <span>Loading messages...</span>
                </div>
            `);
        }

        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.list_messages',
            args: {
                conversation: conversationName,
                limit_page_length: 500
            },
            callback(response) {
                if (conversationName !== currentConversation) {

                    return;
                }
                renderMessages(response.message || []);
            },
            error(error) {
                if (conversationName !== currentConversation) return;

                $('#chat-messages').html(`
                    <div class="wa-empty-chat">
                        <div class="wa-empty-title">
                            Could not load messages
                        </div>
                        <div class="wa-empty-text">
                            ${escapeHtml(extractErrorMessage(
                                error,
                                'Please refresh and try again.'
                            ))}
                        </div>
                    </div>
                `);
            }
        });
    }

    function loadConversations(preserveSelection = true) {
        frappe.call({
            method: 'whatsapp_inbox.api.webhook.list_conversations_with_context',
            args: {
                limit_page_length: 200
            },
            callback(response) {
                allConversations = response.message || [];

                if (preserveSelection && currentConversation) {
                    currentConversationData =
                        allConversations.find(
                            item => item.name === currentConversation
                        ) || null;

                    if (!currentConversationData) {
                        clearSelectedConversation();
                    }
                }

                renderList();
            },
            error(error) {
                $('#conv-list').html(`
                    <div class="wa-empty-list">
                        <div class="wa-empty-list-title">
                            Could not load conversations
                        </div>
                        <div class="wa-empty-list-text">
                            ${escapeHtml(extractErrorMessage(
                                error,
                                'Please refresh and try again.'
                            ))}
                        </div>
                    </div>
                `);
            }
        });
    }

    function clearSelectedConversation() {
        currentConversation = null;
        currentConversationData = null;
        $('.wa-wrap').removeClass('wa-mobile-chat-open');

        $('#chat-header').html(`
            <div class="wa-chat-placeholder">
                Select a conversation
            </div>
        `);

        $('#chat-messages').html(`
            <div class="wa-empty-chat">
                <div class="wa-empty-icon">💬</div>
                <div class="wa-empty-title">Your WhatsApp Inbox</div>
                <div class="wa-empty-text">
                    Select a conversation to view messages and reply.
                </div>
            </div>
        `);

        $('#chat-input').val('');
        updateComposerState();

        renderList();
    }

    function openConversation(conversationName) {

        const conversation = allConversations.find(
            item => item.name === conversationName
        );

        if (!conversation) return;

        currentConversation = conversationName;
        currentConversationData = conversation;
        $('.wa-wrap').addClass('wa-mobile-chat-open');

        renderList();
        renderHeaderLoading(conversation);
        loadConversationContext(conversation);
        loadMessages(conversationName, true);

        updateComposerState();

        if (providerReady && conversation.status !== 'Closed') {
            $('#chat-input').focus();
        }

        conversation.unread_count = 0;
        renderList();

        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.mark_as_read',
            args: {
                conversation: conversationName
            }
        });
    }

    function setSendingState(sending) {
        isSending = sending;
        updateComposerState();

        $('#send-btn').html(
            sending
                ? '<span class="wa-send-spinner"></span>'
                : '➤'
        );
    }

    async function sendCurrentMessage() {
        if (
            isSending ||
            !currentConversation ||
            !currentConversationData
        ) {
            return;
        }

        const input = $('#chat-input');
        const messageText = input.val().trim();

        if (!messageText) return;

        setSendingState(true);

        try {
            const response = await frappe.call({
                method:
                    'whatsapp_inbox.api.webhook.send_message',
                args: {
                    conversation: currentConversation,
                    message_text: messageText
                }
            });

            const result = response.message || {};

            if (result.status !== 'sent') {
                if (
                    result.error_type === 'authentication' ||
                    result.error_type === 'configuration'
                ) {
                    renderProviderStatus({
                        ...result,
                        ready: false
                    });
                }

                frappe.msgprint({
                    title: 'WhatsApp message not sent',
                    message:
                        result.message ||
                        'Meta WhatsApp rejected the message.',
                    indicator: result.retryable ? 'orange' : 'red'
                });
                return;
            }

            input.val('');

            frappe.show_alert({
                message: 'Message sent',
                indicator: 'green'
            });

            loadMessages(currentConversation);
            loadConversations();
        } catch (error) {
            frappe.msgprint({
                title: 'WhatsApp message not sent',
                message: extractErrorMessage(
                    error,
                    'The WhatsApp request failed. Please try again.'
                ),
                indicator: 'red'
            });
        } finally {
            setSendingState(false);

            if (
                currentConversation &&
                providerReady &&
                currentConversationData?.status !== 'Closed'
            ) {
                $('#chat-input').focus();
            }
        }
    }

    function openCrmLinkDialog(conversationName) {
        const existingDoctype = currentConversationData?.linked_deal
            ? 'CRM Deal'
            : 'CRM Lead';
        const existingRecord =
            currentConversationData?.linked_deal ||
            currentConversationData?.linked_lead ||
            '';

        const dialog = new frappe.ui.Dialog({
            title: 'Link conversation to CRM',
            fields: [
                {
                    fieldname: 'link_doctype',
                    fieldtype: 'Select',
                    options: ['CRM Deal', 'CRM Lead'],
                    label: 'Link Type',
                    default: existingDoctype,
                    reqd: 1
                },
                {
                    fieldname: 'record',
                    fieldtype: 'Dynamic Link',
                    options: 'link_doctype',
                    label: 'CRM Record',
                    reqd: 1
                }
            ],
            primary_action_label: 'Link CRM',
            primary_action(values) {
                frappe.call({
                    method:
                        'whatsapp_inbox.api.webhook.link_conversation',
                    args: {
                        conversation: conversationName,
                        link_doctype: values.link_doctype,
                        docname: values.record
                    },
                    callback() {
                        frappe.show_alert({
                            message: 'Conversation linked',
                            indicator: 'green'
                        });

                        dialog.hide();

                        if (currentConversationData) {
                            if (values.link_doctype === 'CRM Deal') {
                                currentConversationData.linked_deal =
                                    values.record;
                            } else {
                                currentConversationData.linked_lead =
                                    values.record;
                                currentConversationData.linked_deal = null;
                            }
                        }

                        loadConversations();

                        if (currentConversationData) {
                            renderHeaderLoading(
                                currentConversationData
                            );
                            loadConversationContext(
                                currentConversationData
                            );
                        }
                    }
                });
            }
        });

        dialog.show();

        if (existingRecord) {
            dialog.set_value('record', existingRecord);
        }
    }

    function openCreateCrmDialog(linkDoctype) {
        if (!currentConversationData) return;

        const recordLabel =
            linkDoctype === 'CRM Deal' ? 'Deal' : 'Lead';
        const displayName = getDisplayName(currentConversationData);
        const defaultName =
            displayName !== currentConversationData.contact_phone
                ? displayName
                : `WhatsApp ${String(
                    currentConversationData.contact_phone || ''
                ).slice(-4)}`;

        const dialog = new frappe.ui.Dialog({
            title: `Create CRM ${recordLabel}`,
            fields: [
                {
                    fieldname: 'display_name',
                    fieldtype: 'Data',
                    label: 'Contact Name',
                    default: defaultName,
                    reqd: 1
                },
                {
                    fieldname: 'organization',
                    fieldtype: 'Data',
                    label: 'Organization'
                }
            ],
            primary_action_label: `Create ${recordLabel}`,
            primary_action(values) {
                dialog.disable_primary_action();

                frappe.call({
                    method:
                        'whatsapp_inbox.api.webhook.create_crm_record_from_conversation',
                    args: {
                        conversation: currentConversation,
                        link_doctype: linkDoctype,
                        display_name: values.display_name,
                        organization: values.organization
                    },
                    freeze: true,
                    freeze_message: `Creating CRM ${recordLabel}…`,
                    callback(response) {
                        const result = response.message || {};

                        if (!result.docname) {
                            dialog.enable_primary_action();
                            return;
                        }

                        if (linkDoctype === 'CRM Deal') {
                            currentConversationData.linked_deal =
                                result.docname;
                        } else {
                            currentConversationData.linked_lead =
                                result.docname;
                            currentConversationData.linked_deal = null;
                        }

                        frappe.show_alert({
                            message: result.created
                                ? `CRM ${recordLabel} created and linked`
                                : `Existing CRM ${recordLabel} linked`,
                            indicator: 'green'
                        });

                        dialog.hide();
                        loadConversations();
                        renderHeaderLoading(currentConversationData);
                        loadConversationContext(currentConversationData);
                    },
                    error() {
                        dialog.enable_primary_action();
                    }
                });
            }
        });

        dialog.show();
    }

    function toggleConversationStatus() {
        if (!currentConversationData) return;

        const newStatus =
            currentConversationData.status === 'Closed'
                ? 'Open'
                : 'Closed';

        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.set_conversation_status',
            args: {
                conversation: currentConversation,
                status: newStatus
            },
            callback() {
                currentConversationData.status = newStatus;
                updateComposerState();

                frappe.show_alert({
                    message:
                        newStatus === 'Closed'
                            ? 'Conversation closed'
                            : 'Conversation reopened',
                    indicator:
                        newStatus === 'Closed'
                            ? 'orange'
                            : 'green'
                });

                renderHeaderLoading(currentConversationData);
                loadConversationContext(currentConversationData);
                loadConversations();
            }
        });
    }

    function unlinkConversation() {
        if (!currentConversation) return;

        frappe.confirm(
            'Remove the CRM Lead/Deal link from this conversation?',
            function() {
                frappe.call({
                    method:
                        'whatsapp_inbox.api.webhook.unlink_conversation',
                    args: {
                        conversation: currentConversation
                    },
                    callback() {
                        frappe.show_alert({
                            message: 'CRM link removed',
                            indicator: 'orange'
                        });

                        loadConversations();

                        if (currentConversationData) {
                            currentConversationData.linked_lead = null;
                            currentConversationData.linked_deal = null;

                            renderHeaderLoading(
                                currentConversationData
                            );

                            loadConversationContext(
                                currentConversationData
                            );
                        }
                    }
                });
            }
        );
    }

    function deleteConversation() {
        if (!currentConversation) return;

        frappe.confirm(
            'Delete this conversation and all its stored messages? This cannot be undone.',
            function() {
                frappe.call({
                    method:
                        'whatsapp_inbox.api.webhook.delete_conversation',
                    args: {
                        conversation: currentConversation
                    },
                    freeze: true,
                    freeze_message: 'Deleting conversation...',
                    callback() {
                        frappe.show_alert({
                            message: 'Conversation deleted',
                            indicator: 'red'
                        });

                        clearSelectedConversation();
                        loadConversations(false);
                    }
                });
            }
        );
    }

    function markAllAsRead() {
        frappe.call({
            method:
                'whatsapp_inbox.api.webhook.mark_all_as_read',
            freeze: true,
            freeze_message: 'Marking conversations as read...',
            callback() {
                allConversations.forEach(conversation => {
                    conversation.unread_count = 0;
                });

                renderList();

                frappe.show_alert({
                    message: 'All conversations marked as read',
                    indicator: 'green'
                });
            }
        });
    }

    $(page.main).on('click', '.wa-item', function() {
        openConversation($(this).attr('data-name'));
    });

    $(page.main).on('click', '.wa-filter', function() {
        currentFilter = $(this).attr('data-filter');

        $('.wa-filter').removeClass('active');
        $(this).addClass('active');

        renderList();
    });

    $(page.main).on('input', '#wa-search-input', function() {
        currentSearch = $(this).val();
        renderList();
    });

    $(page.main).on('click', '#send-btn', function() {
        sendCurrentMessage();
    });

    $(page.main).on('keydown', '#chat-input', function(event) {
        if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            sendCurrentMessage();
        }
    });

    $(page.main).on('click', '#link-crm-btn', function() {
        if (currentConversation) {
            openCrmLinkDialog(currentConversation);
        }
    });

    $(page.main).on('click', '#wa-mobile-back', function() {
        $('.wa-wrap').removeClass('wa-mobile-chat-open');
    });

    $(page.main).on('click', '#conversation-menu-btn', function(event) {
        event.stopPropagation();
        $('#conversation-menu').toggleClass('show');
    });

    $(page.main).on('click', function(event) {
        if (!$(event.target).closest('.wa-header-actions').length) {
            $('#conversation-menu').removeClass('show');
        }
    });

    $(page.main).on('click', '#conversation-menu button', function() {
        const action = $(this).attr('data-action');
        $('#conversation-menu').removeClass('show');

        if (action === 'toggle-status') {
            toggleConversationStatus();
        }

        if (action === 'unlink') {
            unlinkConversation();
        }

        if (action === 'delete') {
            deleteConversation();
        }

        if (action === 'create-lead') {
            openCreateCrmDialog('CRM Lead');
        }

        if (action === 'create-deal') {
            openCreateCrmDialog('CRM Deal');
        }
    });

    $(page.main).on('click', '#wa-mark-all-read', function() {
        markAllAsRead();
    });

    loadProviderStatus();
    loadConversations(false);

    refreshTimer = setInterval(function() {
        if (document.visibilityState === 'hidden') return;

        loadConversations();

        if (currentConversation) {
            loadMessages(currentConversation);
        }
    }, 10000);
    wrapper.waRefreshTimer = refreshTimer;

    $(wrapper).on('remove', function() {
        document.body.classList.remove('wa-inbox-active');

        if (refreshTimer) {
            clearInterval(refreshTimer);
        }
    });
};
