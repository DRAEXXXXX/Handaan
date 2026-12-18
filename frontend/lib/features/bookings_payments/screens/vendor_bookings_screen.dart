import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../../messaging/screens/conversation_thread_screen.dart';
import '../../messaging/services/messaging_repository.dart';
import '../models/milestone3_models.dart';
import '../services/milestone3_api_service.dart';

/// Approved Vendor bookings screen for fulfillment and status transitions.
class VendorBookingsScreen extends StatefulWidget {
  const VendorBookingsScreen({super.key, this.apiService});

  final Milestone3ApiService? apiService;

  @override
  State<VendorBookingsScreen> createState() => _VendorBookingsScreenState();
}

class _VendorBookingsScreenState extends State<VendorBookingsScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<BookingModel> _bookings = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final rows = await _api.listVendorBookings();
      if (!mounted) return;
      setState(() {
        _bookings = rows;
        _loading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _loading = false;
      });
    }
  }

  Future<void> _advanceStatus(BookingModel bk, String newStatus) async {
    try {
      await _api.updateVendorBookingStatus(
        bookingId: bk.id,
        newStatus: newStatus,
      );
      await _load();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(err.toString())));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Vendor Bookings'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh bookings',
            onPressed: _load,
          ),
          const AppDrawerMenuButton(),
        ],
      ),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: 'vendor_bookings',
      ),
      body: SafeArea(
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: AppErrorBanner(
                    message: _error!,
                    onRetry: _load,
                  ),
                ),
              )
            : _bookings.isEmpty
            ? const AppEmptyState(
                icon: Icons.event_note_outlined,
                title: 'No Vendor Bookings Yet',
                subtitle:
                    'Customer direct bookings and accepted quotations will appear here.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: _bookings.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 12),
                  itemBuilder: (context, index) {
                    final bk = _bookings[index];
                    final isPaid = bk.paymentStatus == 'paid';
                    return Card(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    '${bk.bookingReference} • ${bk.serviceName}',
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                                Chip(
                                  label: Text(bk.bookingType.toUpperCase()),
                                  visualDensity: VisualDensity.compact,
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Customer: ${bk.customerName} • Event: ${bk.eventName} (${bk.serviceDate})',
                              style: const TextStyle(
                                fontSize: 12.5,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Amount: ${formatPhp(bk.agreedAmount)} • Booking: ${bk.bookingStatus.toUpperCase()} • Payment: ${bk.paymentStatus.toUpperCase()}',
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (isPaid &&
                                    (bk.bookingStatus == 'confirmed' ||
                                        bk.bookingStatus == 'in_progress')) ...[
                                  if (bk.bookingStatus == 'confirmed')
                                    OutlinedButton(
                                      onPressed: () =>
                                          _advanceStatus(bk, 'in_progress'),
                                      child: const Text('Start Fulfillment'),
                                    ),
                                  ElevatedButton(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 40),
                                    ),
                                    onPressed: () =>
                                        _advanceStatus(bk, 'completed'),
                                    child: const Text('Mark Completed'),
                                  ),
                                ],
                                TextButton.icon(
                                  onPressed: () async {
                                    try {
                                      final conv =
                                          await LiveMessagingRepository()
                                              .createOrGetConversation(
                                                bookingId: bk.id,
                                              );
                                      if (!context.mounted) return;
                                      await Navigator.of(context).push(
                                        MaterialPageRoute<void>(
                                          builder: (_) =>
                                              ConversationThreadScreen(
                                                conversation: conv,
                                                viewerRole: 'vendor',
                                              ),
                                        ),
                                      );
                                    } catch (err) {
                                      if (!context.mounted) return;
                                      ScaffoldMessenger.of(
                                        context,
                                      ).showSnackBar(
                                        SnackBar(
                                          content: Text(err.toString()),
                                        ),
                                      );
                                    }
                                  },
                                  icon: const Icon(
                                    Icons.chat_bubble_outline,
                                    size: 18,
                                  ),
                                  label: const Text('Message Customer'),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
      ),
    );
  }
}
