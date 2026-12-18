import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../models/messaging_models.dart';
import '../services/messaging_repository.dart';

class ConversationThreadScreen extends StatefulWidget {
  const ConversationThreadScreen({
    super.key,
    required this.conversation,
    this.repository,
    this.viewerRole = 'customer',
  });

  final ConversationModel conversation;
  final MessagingRepository? repository;
  final String viewerRole;

  @override
  State<ConversationThreadScreen> createState() =>
      _ConversationThreadScreenState();
}

class _ConversationThreadScreenState extends State<ConversationThreadScreen> {
  late final MessagingRepository _repository =
      widget.repository ?? LiveMessagingRepository();

  final TextEditingController _composerController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  bool _isLoading = true;
  bool _isLoadingEarlier = false;
  bool _isSending = false;
  bool _hasMore = false;
  int _currentPage = 1;
  String? _loadError;
  String? _sendError;
  String? _failedDraftBody;
  List<MessageModel> _messages = const [];

  @override
  void initState() {
    super.initState();
    _loadInitial();
  }

  @override
  void dispose() {
    _composerController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _loadInitial() async {
    setState(() {
      _isLoading = true;
      _loadError = null;
    });
    try {
      final page = await _repository.listMessages(
        widget.conversation.id,
        page: 1,
        pageSize: 50,
      );
      if (widget.conversation.unreadCount > 0 ||
          page.items.any(
            (m) => !m.isRead && m.senderRole != widget.viewerRole,
          )) {
        try {
          await _repository.markConversationRead(widget.conversation.id);
        } catch (_) {
          // Best-effort read acknowledgement; keep thread usable.
        }
      }
      if (!mounted) return;
      setState(() {
        _messages = page.items;
        _currentPage = page.page;
        _hasMore = page.hasMore;
        _isLoading = false;
      });
      _scrollToBottom();
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loadError = error.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _loadEarlier() async {
    if (_isLoadingEarlier || !_hasMore) return;
    setState(() {
      _isLoadingEarlier = true;
    });
    try {
      final nextPage = await _repository.listMessages(
        widget.conversation.id,
        page: _currentPage + 1,
        pageSize: 50,
      );
      if (!mounted) return;
      setState(() {
        _messages = [...nextPage.items, ..._messages];
        _currentPage = nextPage.page;
        _hasMore = nextPage.hasMore;
        _isLoadingEarlier = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isLoadingEarlier = false;
        _sendError = error.toString();
      });
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.jumpTo(_scrollController.position.maxScrollExtent);
      }
    });
  }

  Future<void> _submitMessage([String? overrideBody]) async {
    if (_isSending) return;
    final text = (overrideBody ?? _composerController.text).trim();
    if (text.isEmpty) {
      setState(() {
        _sendError = 'Please enter a message before sending.';
      });
      return;
    }
    if (text.length > 2000) {
      setState(() {
        _sendError = 'Messages cannot exceed 2000 characters.';
      });
      return;
    }

    setState(() {
      _isSending = true;
      _sendError = null;
      _failedDraftBody = null;
    });

    try {
      final created = await _repository.sendMessage(
        widget.conversation.id,
        text,
      );
      if (!mounted) return;
      if (overrideBody == null || _composerController.text.trim() == text) {
        _composerController.clear();
      }
      setState(() {
        _messages = [..._messages, created];
        _isSending = false;
      });
      _scrollToBottom();
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _isSending = false;
        _sendError = error.toString();
        _failedDraftBody = text;
      });
    }
  }

  String _formatTime(DateTime dt) {
    final local = dt.toLocal();
    final hour = local.hour % 12 == 0 ? 12 : local.hour % 12;
    final minute = local.minute.toString().padLeft(2, '0');
    final period = local.hour >= 12 ? 'PM' : 'AM';
    return '$hour:$minute $period';
  }

  @override
  Widget build(BuildContext context) {
    final counterpart = widget.viewerRole == 'vendor'
        ? widget.conversation.customerName
        : widget.conversation.vendorName;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(counterpart, overflow: TextOverflow.ellipsis),
            if (widget.conversation.subject != null &&
                widget.conversation.subject!.isNotEmpty)
              Text(
                widget.conversation.subject!,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                  fontWeight: FontWeight.w400,
                ),
                overflow: TextOverflow.ellipsis,
              ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh messages',
            icon: const Icon(Icons.refresh),
            onPressed: _isLoading ? null : _loadInitial,
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(child: _buildThreadBody()),
          if (_sendError != null)
            Container(
              width: double.infinity,
              color: AppColors.errorLight,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      _sendError!,
                      style: const TextStyle(
                        color: AppColors.error,
                        fontSize: 12,
                      ),
                    ),
                  ),
                  if (_failedDraftBody != null)
                    TextButton(
                      onPressed: _isSending
                          ? null
                          : () => _submitMessage(_failedDraftBody),
                      child: const Text('Retry'),
                    ),
                ],
              ),
            ),
          _buildComposer(),
        ],
      ),
    );
  }

  Widget _buildThreadBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_loadError != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.error_outline, size: 44, color: AppColors.error),
              const SizedBox(height: 12),
              Text(
                'Unable to load messages',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              Text(
                _loadError!,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.textSecondary),
              ),
              const SizedBox(height: 16),
              ElevatedButton(
                onPressed: _loadInitial,
                child: const Text('Retry'),
              ),
            ],
          ),
        ),
      );
    }
    if (_messages.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'No messages yet. Send a message below to start the conversation.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppColors.textSecondary),
          ),
        ),
      );
    }

    return ListView.builder(
      controller: _scrollController,
      padding: const EdgeInsets.all(16),
      itemCount: _messages.length + (_hasMore ? 1 : 0),
      itemBuilder: (context, index) {
        if (_hasMore && index == 0) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Center(
              child: TextButton(
                onPressed: _isLoadingEarlier ? null : _loadEarlier,
                child: Text(
                  _isLoadingEarlier
                      ? 'Loading earlier...'
                      : 'Load earlier messages',
                ),
              ),
            ),
          );
        }
        final msg = _messages[_hasMore ? index - 1 : index];
        final isMine = msg.senderRole == widget.viewerRole;
        return Align(
          alignment: isMine ? Alignment.centerRight : Alignment.centerLeft,
          child: Container(
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            constraints: const BoxConstraints(maxWidth: 320),
            decoration: BoxDecoration(
              color: isMine ? AppColors.primary : AppColors.surface,
              borderRadius: BorderRadius.circular(14),
              border: isMine ? null : Border.all(color: AppColors.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  msg.senderName,
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                    color: isMine ? Colors.white70 : AppColors.textMuted,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  msg.body,
                  style: TextStyle(
                    color: isMine ? Colors.white : AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  _formatTime(msg.sentAt),
                  style: TextStyle(
                    fontSize: 10,
                    color: isMine ? Colors.white70 : AppColors.textMuted,
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildComposer() {
    return SafeArea(
      top: false,
      child: Container(
        padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
        decoration: const BoxDecoration(
          color: AppColors.surface,
          border: Border(top: BorderSide(color: AppColors.border)),
        ),
        child: Row(
          children: [
            Expanded(
              child: TextField(
                controller: _composerController,
                minLines: 1,
                maxLines: 4,
                maxLength: 2000,
                textInputAction: TextInputAction.send,
                onSubmitted: (_) => _submitMessage(),
                decoration: const InputDecoration(
                  hintText: 'Write a message...',
                  counterText: '',
                ),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filled(
              tooltip: 'Send message',
              onPressed: _isSending ? null : () => _submitMessage(),
              icon: _isSending
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: Colors.white,
                      ),
                    )
                  : const Icon(Icons.send),
            ),
          ],
        ),
      ),
    );
  }
}
