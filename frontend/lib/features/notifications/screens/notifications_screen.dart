import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../bookings_payments/screens/customer_bookings_screen.dart';
import '../../bookings_payments/screens/customer_inquiries_screen.dart';
import '../../bookings_payments/screens/vendor_bookings_screen.dart';
import '../../bookings_payments/screens/vendor_inquiries_screen.dart';
import '../../messaging/screens/conversations_screen.dart';
import '../../reviews_support/screens/customer_reviews_screen.dart';
import '../../reviews_support/screens/support_center_screen.dart';
import '../../reviews_support/screens/vendor_reviews_screen.dart';
import '../models/notification_models.dart';
import '../services/notification_repository.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({
    super.key,
    this.repository,
    this.isVendorOverride,
    this.isAuthenticatedOverride,
  });

  final NotificationRepository? repository;
  final bool? isVendorOverride;
  final bool? isAuthenticatedOverride;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  late final NotificationRepository _repository =
      widget.repository ?? LiveNotificationRepository();

  bool _isLoading = true;
  bool _unreadOnly = false;
  bool _markingAll = false;
  String? _error;
  List<NotificationModel> _items = const [];
  int _unreadCount = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final page = await _repository.listNotifications(unreadOnly: _unreadOnly);
      if (!mounted) return;
      setState(() {
        _items = page.items;
        _unreadCount = page.unreadCount;
        _isLoading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _markAllRead() async {
    if (_markingAll || _unreadCount == 0) return;
    setState(() => _markingAll = true);
    try {
      await _repository.markAllRead();
      if (!mounted) return;
      await _load();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(err.toString())));
    } finally {
      if (mounted) setState(() => _markingAll = false);
    }
  }

  Future<void> _handleNotificationTap(NotificationModel item) async {
    if (!item.isRead) {
      try {
        await _repository.markRead(item.id);
      } catch (_) {
        // Best-effort read acknowledgement before navigating.
      }
    }
    if (!mounted) return;

    final isAuthenticated =
        widget.isAuthenticatedOverride ?? AppSession.instance.isAuthenticated;
    if (!isAuthenticated) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please sign in to view this item.'),
        ),
      );
      return;
    }

    final isVendor =
        widget.isVendorOverride ?? AppSession.instance.isApprovedVendor;
    final destination = _resolveDestination(item, isVendor: isVendor);

    if (destination == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('This notification target is not available.'),
        ),
      );
      await _load();
      return;
    }

    await Navigator.of(
      context,
    ).push(MaterialPageRoute<void>(builder: (_) => destination));
    if (mounted) {
      await _load();
    }
  }

  Widget? _resolveDestination(
    NotificationModel item, {
    required bool isVendor,
  }) {
    final type = item.notificationType;
    final entity = item.referenceEntity;

    if (type == 'new_message' ||
        entity == 'conversation' ||
        entity == 'message') {
      return ConversationsScreen(isVendorView: isVendor);
    }
    if (type == 'review_received' || entity == 'review') {
      return isVendor
          ? const VendorReviewsScreen(isVendorPortal: true)
          : const CustomerReviewsScreen();
    }
    if (entity == 'support_ticket' || entity == 'complaint') {
      return const SupportCenterScreen();
    }
    if (type == 'booking_update' ||
        type == 'payment_update' ||
        entity == 'booking' ||
        entity == 'payment' ||
        entity == 'payout') {
      return isVendor
          ? const VendorBookingsScreen()
          : const CustomerBookingsScreen();
    }
    if (type == 'inquiry_response' ||
        type == 'quotation_received' ||
        entity == 'inquiry' ||
        entity == 'quotation') {
      return isVendor
          ? const VendorInquiriesScreen()
          : const CustomerInquiriesScreen();
    }
    return null;
  }

  IconData _iconForType(String type) {
    return switch (type) {
      'new_message' => Icons.chat_bubble_outline,
      'review_received' => Icons.star_outline,
      'booking_update' => Icons.event_available_outlined,
      'payment_update' => Icons.payments_outlined,
      'admin_notice' => Icons.support_agent_outlined,
      _ => Icons.notifications_none,
    };
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          if (_unreadCount > 0)
            TextButton(
              onPressed: _markingAll ? null : _markAllRead,
              child: Text(_markingAll ? 'Updating...' : 'Mark all read'),
            ),
          IconButton(
            tooltip: 'Refresh notifications',
            icon: const Icon(Icons.refresh),
            onPressed: _isLoading ? null : _load,
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 10, 16, 6),
            child: Row(
              children: [
                ChoiceChip(
                  label: const Text('All'),
                  selected: !_unreadOnly,
                  onSelected: (_) {
                    if (_unreadOnly) {
                      setState(() => _unreadOnly = false);
                      _load();
                    }
                  },
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: Text('Unread ($_unreadCount)'),
                  selected: _unreadOnly,
                  onSelected: (_) {
                    if (!_unreadOnly) {
                      setState(() => _unreadOnly = true);
                      _load();
                    }
                  },
                ),
              ],
            ),
          ),
          Expanded(child: _buildBody()),
        ],
      ),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(
                Icons.notifications_off_outlined,
                size: 48,
                color: AppColors.error,
              ),
              const SizedBox(height: 12),
              Text(
                'Unable to load notifications',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              Text(_error!, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _load, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }
    if (_items.isEmpty) {
      return Center(
        child: Text(
          _unreadOnly ? 'No unread notifications.' : 'No notifications yet.',
          style: const TextStyle(color: AppColors.textSecondary),
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _items.length,
        separatorBuilder: (_, _) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final item = _items[index];
          return Card(
            margin: EdgeInsets.zero,
            color: item.isRead ? AppColors.surface : AppColors.primaryLight,
            child: ListTile(
              leading: Icon(
                _iconForType(item.notificationType),
                color: item.isRead ? AppColors.textMuted : AppColors.primary,
              ),
              title: Text(
                item.title,
                style: TextStyle(
                  fontWeight: item.isRead ? FontWeight.w500 : FontWeight.w700,
                ),
              ),
              subtitle: Text(item.body),
              trailing: item.isRead
                  ? null
                  : const Icon(
                      Icons.circle,
                      size: 10,
                      color: AppColors.primary,
                    ),
              onTap: () => _handleNotificationTap(item),
            ),
          );
        },
      ),
    );
  }
}
