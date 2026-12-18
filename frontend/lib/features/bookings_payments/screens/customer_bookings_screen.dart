import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../../messaging/screens/conversation_thread_screen.dart';
import '../../messaging/services/messaging_repository.dart';
import '../../reviews_support/screens/submit_review_sheet.dart';
import '../../reviews_support/screens/support_center_screen.dart';
import '../models/milestone3_models.dart';
import '../services/milestone3_api_service.dart';

/// Customer bookings screen supporting direct & quotation bookings, Xendit sandbox
/// payment initiation, and explicit server-to-server status verification.
class CustomerBookingsScreen extends StatefulWidget {
  const CustomerBookingsScreen({
    super.key,
    this.highlightBookingId,
    this.apiService,
    this.launchCheckoutUrlOverride,
  });

  final String? highlightBookingId;
  final Milestone3ApiService? apiService;
  final Future<bool> Function(Uri url)? launchCheckoutUrlOverride;

  /// Validates that a gateway checkout URL uses HTTPS and an expected Xendit domain.
  static Uri? parseValidXenditCheckoutUri(String? rawUrl) {
    if (rawUrl == null || rawUrl.trim().isEmpty) return null;
    final uri = Uri.tryParse(rawUrl.trim());
    if (uri == null || uri.scheme.toLowerCase() != 'https') return null;
    final host = uri.host.toLowerCase();
    if (host != 'xendit.co' && !host.endsWith('.xendit.co')) return null;
    return uri;
  }

  @override
  State<CustomerBookingsScreen> createState() => _CustomerBookingsScreenState();
}

class _CustomerBookingsScreenState extends State<CustomerBookingsScreen>
    with WidgetsBindingObserver {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<BookingModel> _bookings = const [];
  Map<String, RefundRecordModel> _refundsByBookingId = const {};
  String? _pendingReturnPaymentId;
  bool _verifyingOnReturn = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed &&
        _pendingReturnPaymentId != null &&
        !_verifyingOnReturn) {
      _verifyPendingOnReturn();
    }
  }

  Future<void> _verifyPendingOnReturn() async {
    final paymentId = _pendingReturnPaymentId;
    if (paymentId == null) return;
    _verifyingOnReturn = true;
    try {
      final result = await _api.verifyPaymentStatus(paymentId);
      if (!mounted) return;
      if (result.status == 'paid') {
        _pendingReturnPaymentId = null;
      }
      await _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Payment status after return: ${result.status.toUpperCase()}',
          ),
        ),
      );
    } catch (_) {
      // User can still tap Verify Status with Server manually.
    } finally {
      _verifyingOnReturn = false;
    }
  }

  Future<bool> _launchCheckoutUri(Uri uri) async {
    final override = widget.launchCheckoutUrlOverride;
    try {
      if (override != null) return await override(uri);
      return await launchUrl(uri, mode: LaunchMode.externalApplication);
    } on PlatformException {
      return false;
    } catch (_) {
      return false;
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final rows = await _api.listCustomerBookings();
      List<RefundRecordModel> refunds = const [];
      try {
        refunds = await _api.listMyRefunds();
      } catch (_) {
        refunds = const [];
      }
      final refundMap = <String, RefundRecordModel>{};
      for (final r in refunds) {
        refundMap.putIfAbsent(r.bookingId, () => r);
      }
      if (!mounted) return;
      setState(() {
        _bookings = rows;
        _refundsByBookingId = refundMap;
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

  Future<void> _openXenditPaymentDialog(BookingModel booking) async {
    if (!booking.canInitiatePayment) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'Cancelled, refunded, or settled bookings cannot initiate payment.',
            ),
          ),
        );
      }
      return;
    }

    var selectedMethod = 'xendit_qrph';
    PaymentSessionModel? session;
    String? dialogError;
    var busy = false;

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setLocalState) => AlertDialog(
          backgroundColor: AppColors.surface,
          scrollable: true,
          insetPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 24,
          ),
          title: Text('Pay ${booking.bookingReference}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${booking.serviceName} (${formatPhp(booking.agreedAmount)})',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 8),
              const Text(
                'Payments execute via Xendit sandbox. Redirects are never treated as proof; confirmation happens only after backend server-to-server verification.',
                style: TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                ),
              ),
              const SizedBox(height: 12),
              if (session == null)
                DropdownButtonFormField<String>(
                  initialValue: selectedMethod,
                  isExpanded: true,
                  decoration: const InputDecoration(
                    labelText: 'Xendit Payment Channel',
                  ),
                  items: const [
                    DropdownMenuItem(
                      value: 'xendit_qrph',
                      child: Text(
                        'QRPh (GCash / Maya / Bank App)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'xendit_ewallet',
                      child: Text(
                        'E-Wallet (GCash / Maya)',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'xendit_card',
                      child: Text(
                        'Credit / Debit Card',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    DropdownMenuItem(
                      value: 'xendit_bank_transfer',
                      child: Text(
                        'Direct Debit / Bank Transfer',
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                  ],
                  onChanged: (val) {
                    if (val != null) {
                      setLocalState(() => selectedMethod = val);
                    }
                  },
                )
              else ...[
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.background,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: AppColors.border),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Ref: ${session!.paymentReference}',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 4),
                      Text('Status: ${session!.status.toUpperCase()}'),
                      Text(
                        'Platform Fee (${session!.platformFeeRatePercent.toStringAsFixed(2)}% provisional): ${formatPhp(session!.platformFeeAmount)}',
                        style: const TextStyle(fontSize: 12),
                      ),
                      if (session!.checkoutUrl != null) ...[
                        const SizedBox(height: 8),
                        SelectableText(
                          session!.checkoutUrl!,
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.primary,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: [
                            OutlinedButton.icon(
                              onPressed: busy
                                  ? null
                                  : () async {
                                      final uri = CustomerBookingsScreen
                                          .parseValidXenditCheckoutUri(
                                        session!.checkoutUrl,
                                      );
                                      if (uri == null) {
                                        setLocalState(() {
                                          dialogError =
                                              'Invalid or insecure Xendit checkout URL.';
                                        });
                                        return;
                                      }
                                      _pendingReturnPaymentId =
                                          session!.paymentId;
                                      final launched =
                                          await _launchCheckoutUri(uri);
                                      if (!launched && dialogContext.mounted) {
                                        setLocalState(() {
                                          dialogError =
                                              'Could not open browser for checkout. You can copy the URL below.';
                                        });
                                      }
                                    },
                              icon: const Icon(Icons.open_in_new, size: 16),
                              label: const Text('Open Xendit Checkout'),
                            ),
                            TextButton.icon(
                              onPressed: () {
                                Clipboard.setData(
                                  ClipboardData(text: session!.checkoutUrl!),
                                );
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(
                                    content: Text('Checkout URL copied.'),
                                  ),
                                );
                              },
                              icon: const Icon(Icons.copy, size: 16),
                              label: const Text('Copy URL'),
                            ),
                          ],
                        ),
                      ],
                    ],
                  ),
                ),
              ],
              if (dialogError != null) ...[
                const SizedBox(height: 10),
                Text(
                  dialogError!,
                  style: const TextStyle(
                    fontSize: 12,
                    color: AppColors.error,
                  ),
                ),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: busy ? null : () => Navigator.of(dialogContext).pop(),
              child: const Text('Close'),
            ),
            if (session == null)
              ElevatedButton(
                style: ElevatedButton.styleFrom(
                  minimumSize: const Size(0, 44),
                ),
                onPressed: busy
                    ? null
                    : () async {
                        setLocalState(() {
                          busy = true;
                          dialogError = null;
                        });
                        try {
                          final created = await _api.initiateXenditPayment(
                            booking.id,
                            paymentMethod: selectedMethod,
                          );
                          final uri = CustomerBookingsScreen
                              .parseValidXenditCheckoutUri(
                            created.checkoutUrl,
                          );
                          String? launchErr;
                          if (uri == null) {
                            launchErr =
                                'Invalid or insecure Xendit checkout URL returned.';
                          } else {
                            _pendingReturnPaymentId = created.paymentId;
                            final launched = await _launchCheckoutUri(uri);
                            if (!launched) {
                              launchErr =
                                  'Could not open external browser. Tap Open Xendit Checkout or Copy URL.';
                            }
                          }
                          if (!dialogContext.mounted) return;
                          setLocalState(() {
                            session = created;
                            dialogError = launchErr;
                            busy = false;
                          });
                        } catch (err) {
                          if (!dialogContext.mounted) return;
                          setLocalState(() {
                            dialogError = err.toString();
                            busy = false;
                          });
                        }
                      },
                child: Text(
                  busy ? 'Initiating Checkout...' : 'Create Xendit Invoice',
                ),
              )
            else
              ElevatedButton(
                style: ElevatedButton.styleFrom(
                  minimumSize: const Size(0, 44),
                ),
                onPressed: busy
                    ? null
                    : () async {
                        setLocalState(() {
                          busy = true;
                          dialogError = null;
                        });
                        try {
                          final verified = await _api.verifyPaymentStatus(
                            session!.paymentId,
                          );
                          setLocalState(() {
                            session = verified;
                            busy = false;
                          });
                          if (verified.status == 'paid') {
                            if (dialogContext.mounted) {
                              Navigator.of(dialogContext).pop();
                            }
                            await _load();
                          }
                        } catch (err) {
                          setLocalState(() {
                            dialogError = err.toString();
                            busy = false;
                          });
                        }
                      },
                child: const Text('Verify Status with Server'),
              ),
          ],
        ),
      ),
    );
    await _load();
  }

  Future<void> _verifyExistingPayment(BookingModel booking) async {
    final paymentId = booking.latestPaymentId;
    if (paymentId == null) return;
    try {
      final result = await _api.verifyPaymentStatus(paymentId);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Server verification status: ${result.status.toUpperCase()}',
          ),
        ),
      );
      await _load();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(err.toString())));
    }
  }

  Future<void> _cancelBooking(BookingModel booking) async {
    try {
      await _api.cancelCustomerBooking(
        booking.id,
        reason: 'Cancelled by customer',
      );
      await _load();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(err.toString())));
    }
  }

  Future<void> _openRefundRequestDialog(BookingModel booking) async {
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => _RefundRequestDialog(
        booking: booking,
        onSubmit: (reason) => _api.requestBookingRefund(
          booking.id,
          reason: reason,
        ),
        onSuccess: (created) async {
          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                'Refund request ${created.refundReference} submitted.',
              ),
            ),
          );
          await _load();
        },
      ),
    );
  }

  Future<void> _openBookingChat(BookingModel bk) async {
    try {
      final conv = await LiveMessagingRepository().createOrGetConversation(
        bookingId: bk.id,
      );
      if (!mounted) return;
      await Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => ConversationThreadScreen(
            conversation: conv,
            viewerRole: 'customer',
          ),
        ),
      );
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
        title: const Text('My Bookings'),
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
        activeItemId: 'customer_bookings',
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
                icon: Icons.event_available_outlined,
                title: 'No Bookings Yet',
                subtitle:
                    'Use Direct Book or accept a Vendor Quotation to create your first Handaan booking.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: _bookings.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 12),
                  itemBuilder: (context, index) {
                    final bk = _bookings[index];
                    final isHighlighted = widget.highlightBookingId == bk.id;
                    return Card(
                      shape: isHighlighted
                          ? RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(14),
                              side: const BorderSide(
                                color: AppColors.primary,
                                width: 1.5,
                              ),
                            )
                          : null,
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
                                      color: AppColors.textPrimary,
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
                              '${bk.vendorBusinessName} • ${bk.eventName}',
                              style: const TextStyle(
                                fontSize: 13,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Wrap(
                              spacing: 8,
                              runSpacing: 6,
                              children: [
                                Chip(
                                  label: Text('Date: ${bk.serviceDate}'),
                                  visualDensity: VisualDensity.compact,
                                ),
                                Chip(
                                  label: Text(
                                    'Booking: ${bk.bookingStatus.toUpperCase()}',
                                  ),
                                  visualDensity: VisualDensity.compact,
                                ),
                                Chip(
                                  label: Text(
                                    'Payment: ${bk.paymentStatus.toUpperCase()}',
                                  ),
                                  visualDensity: VisualDensity.compact,
                                ),
                                if (_refundsByBookingId[bk.id] != null)
                                  Chip(
                                    label: Text(
                                      'Refund: ${_refundsByBookingId[bk.id]!.status.toUpperCase()}',
                                    ),
                                    visualDensity: VisualDensity.compact,
                                  ),
                              ],
                            ),
                            if (_refundsByBookingId[bk.id]?.decisionReason != null) ...[
                              const SizedBox(height: 4),
                              Text(
                                'Admin decision: ${_refundsByBookingId[bk.id]!.decisionReason!}',
                                style: const TextStyle(
                                  fontSize: 12.5,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                            ],
                            const SizedBox(height: 8),
                            Text(
                              'Agreed Amount: ${formatPhp(bk.agreedAmount)}',
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w800,
                                color: AppColors.primary,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: [
                                if (bk.canInitiatePayment)
                                  ElevatedButton.icon(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 40),
                                    ),
                                    onPressed: () =>
                                        _openXenditPaymentDialog(bk),
                                    icon: const Icon(
                                      Icons.payments_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Pay via Xendit'),
                                  ),
                                if (bk.latestPaymentId != null &&
                                    bk.paymentStatus != 'paid' &&
                                    bk.bookingStatus != 'cancelled' &&
                                    bk.paymentStatus != 'refunded')
                                  OutlinedButton(
                                    onPressed: () => _verifyExistingPayment(bk),
                                    child: const Text('Verify Payment'),
                                  ),
                                if (bk.canInitiatePayment)
                                  TextButton(
                                    onPressed: () => _cancelBooking(bk),
                                    child: const Text('Cancel Booking'),
                                  ),
                                if (bk.canRequestRefund &&
                                    (_refundsByBookingId[bk.id] == null ||
                                        _refundsByBookingId[bk.id]!.status ==
                                            'rejected' ||
                                        _refundsByBookingId[bk.id]!.status ==
                                            'failed'))
                                  OutlinedButton.icon(
                                    onPressed: () =>
                                        _openRefundRequestDialog(bk),
                                    icon: const Icon(
                                      Icons.assignment_return_outlined,
                                      size: 18,
                                    ),
                                    label: const Text(
                                      'Request Cancellation / Refund',
                                    ),
                                  ),
                                if (bk.bookingStatus == 'completed')
                                  OutlinedButton.icon(
                                    onPressed: () async {
                                      final review =
                                          await showSubmitReviewDialog(
                                            context,
                                            bookingId: bk.id,
                                            bookingReference:
                                                bk.bookingReference,
                                          );
                                      if (review != null && context.mounted) {
                                        ScaffoldMessenger.of(
                                          context,
                                        ).showSnackBar(
                                          const SnackBar(
                                            content: Text(
                                              'Thank you! Your review has been submitted.',
                                            ),
                                          ),
                                        );
                                      }
                                    },
                                    icon: const Icon(
                                      Icons.star_outline,
                                      size: 18,
                                    ),
                                    label: const Text('Leave Review'),
                                  ),
                                TextButton.icon(
                                  onPressed: () => _openBookingChat(bk),
                                  icon: const Icon(
                                    Icons.chat_bubble_outline,
                                    size: 18,
                                  ),
                                  label: const Text('Message Vendor'),
                                ),
                                TextButton.icon(
                                  onPressed: () {
                                    Navigator.of(context).push(
                                      MaterialPageRoute<void>(
                                        builder: (_) => SupportCenterScreen(
                                          initialBookingId: bk.id,
                                          initialBookingReference:
                                              bk.bookingReference,
                                        ),
                                      ),
                                    );
                                  },
                                  icon: const Icon(
                                    Icons.report_problem_outlined,
                                    size: 18,
                                  ),
                                  label: const Text('Report Issue'),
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


class _RefundRequestDialog extends StatefulWidget {
  const _RefundRequestDialog({
    required this.booking,
    required this.onSubmit,
    required this.onSuccess,
  });

  final BookingModel booking;
  final Future<RefundRecordModel> Function(String reason) onSubmit;
  final Future<void> Function(RefundRecordModel created) onSuccess;

  @override
  State<_RefundRequestDialog> createState() => _RefundRequestDialogState();
}

class _RefundRequestDialogState extends State<_RefundRequestDialog> {
  final TextEditingController _controller = TextEditingController();
  String? _dialogError;
  bool _busy = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('Request Refund • ${widget.booking.bookingReference}'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Booking amount: ${formatPhp(widget.booking.agreedAmount)}',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 6),
            const Text(
              'Paid bookings require administrator review before cancellation and Xendit refund processing.',
              style: TextStyle(fontSize: 12.5, color: AppColors.textSecondary),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _controller,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Cancellation / Refund Reason',
                hintText: 'Explain why you need to cancel and refund this booking',
                border: OutlineInputBorder(),
              ),
            ),
            if (_dialogError != null) ...[
              const SizedBox(height: 10),
              Text(
                _dialogError!,
                style: const TextStyle(color: AppColors.error, fontSize: 12.5),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _busy
              ? null
              : () async {
                  final reason = _controller.text.trim();
                  if (reason.length < 5) {
                    setState(() {
                      _dialogError =
                          'Please enter at least 5 characters explaining your reason.';
                    });
                    return;
                  }
                  setState(() {
                    _busy = true;
                    _dialogError = null;
                  });
                  try {
                    final created = await widget.onSubmit(reason);
                    if (!context.mounted) return;
                    Navigator.of(context).pop();
                    await widget.onSuccess(created);
                  } catch (err) {
                    if (!mounted) return;
                    setState(() {
                      _dialogError = err.toString();
                      _busy = false;
                    });
                  }
                },
          child: Text(_busy ? 'Submitting...' : 'Submit Refund Request'),
        ),
      ],
    );
  }
}
