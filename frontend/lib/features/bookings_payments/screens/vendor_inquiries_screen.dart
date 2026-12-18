import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../models/milestone3_models.dart';
import '../services/milestone3_api_service.dart';

/// Approved Vendor screen for inspecting incoming Custom Inquiries and sending quotations.
class VendorInquiriesScreen extends StatefulWidget {
  const VendorInquiriesScreen({super.key, this.apiService});

  final Milestone3ApiService? apiService;

  @override
  State<VendorInquiriesScreen> createState() => _VendorInquiriesScreenState();
}

class _VendorInquiriesScreenState extends State<VendorInquiriesScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<ServiceInquiryModel> _inquiries = const [];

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
      final rows = await _api.listVendorInquiries();
      if (!mounted) return;
      setState(() {
        _inquiries = rows;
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

  Future<void> _openSendQuotationDialog(ServiceInquiryModel inquiry) async {
    final formKey = GlobalKey<FormState>();
    final matchingService = inquiry.requestedServices
        .where((s) => s.serviceId != null)
        .firstOrNull;
    final itemNameCtrl = TextEditingController(
      text: matchingService?.serviceName ?? 'Custom Event Package',
    );
    final unitPriceCtrl = TextEditingController(
      text: inquiry.budgetAmount != null
          ? inquiry.budgetAmount!.round().toString()
          : '45000',
    );
    final chargesCtrl = TextEditingController(text: '0');
    final discountCtrl = TextEditingController(text: '0');
    final termsCtrl = TextEditingController(
      text: 'Settlement required via Xendit to confirm event date.',
    );
    var validUntil = DateTime.now().add(const Duration(days: 14));
    var saving = false;
    String? dialogError;

    String iso(DateTime d) {
      final m = d.month.toString().padLeft(2, '0');
      final day = d.day.toString().padLeft(2, '0');
      return '${d.year}-$m-$day';
    }

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setLocalState) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Send Vendor Quotation'),
          content: SingleChildScrollView(
            child: Form(
              key: formKey,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextFormField(
                    controller: itemNameCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Quotation Item / Package Title',
                    ),
                    validator: (val) => (val == null || val.trim().length < 2)
                        ? 'Required'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: unitPriceCtrl,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      labelText: 'Package / Service Price (PHP)',
                    ),
                    validator: (val) {
                      final n = double.tryParse((val ?? '').trim());
                      if (n == null || n <= 0) return 'Enter positive amount';
                      return null;
                    },
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: chargesCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                            labelText: 'Extra Charges',
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextFormField(
                          controller: discountCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                            labelText: 'Discount',
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text('Valid Until: ${iso(validUntil)}'),
                    trailing: TextButton(
                      onPressed: () async {
                        final now = DateTime.now();
                        final picked = await showDatePicker(
                          context: dialogContext,
                          initialDate: validUntil,
                          firstDate: DateTime(now.year, now.month, now.day),
                          lastDate: DateTime(now.year + 2),
                        );
                        if (picked != null) {
                          setLocalState(() => validUntil = picked);
                        }
                      },
                      child: const Text('Select'),
                    ),
                  ),
                  TextFormField(
                    controller: termsCtrl,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      labelText: 'Terms & Conditions',
                    ),
                  ),
                  if (dialogError != null) ...[
                    const SizedBox(height: 8),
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
            ),
          ),
          actions: [
            TextButton(
              onPressed: saving ? null : () => Navigator.of(dialogContext).pop(),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: saving
                  ? null
                  : () async {
                      if (!(formKey.currentState?.validate() ?? false)) return;
                      setLocalState(() {
                        saving = true;
                        dialogError = null;
                      });
                      try {
                        await _api.submitQuotation(
                          inquiryId: inquiry.id,
                          items: [
                            {
                              if (matchingService?.serviceId != null)
                                'service_id': matchingService!.serviceId,
                              'item_name': itemNameCtrl.text.trim(),
                              'quantity': 1,
                              'unit_price': double.parse(
                                unitPriceCtrl.text.trim(),
                              ),
                            },
                          ],
                          additionalCharges:
                              double.tryParse(chargesCtrl.text.trim()) ?? 0,
                          discountAmount:
                              double.tryParse(discountCtrl.text.trim()) ?? 0,
                          validUntil: iso(validUntil),
                          termsAndConditions: termsCtrl.text.trim(),
                        );
                        if (dialogContext.mounted) {
                          Navigator.of(dialogContext).pop();
                        }
                        await _load();
                      } catch (err) {
                        setLocalState(() {
                          dialogError = err.toString();
                          saving = false;
                        });
                      }
                    },
              child: const Text('Send Quotation'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Incoming Vendor Inquiries'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh inquiries',
            onPressed: _load,
          ),
          const AppDrawerMenuButton(),
        ],
      ),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: 'vendor_inquiries',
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
            : _inquiries.isEmpty
            ? const AppEmptyState(
                icon: Icons.inbox_outlined,
                title: 'No Inquiries Assigned Yet',
                subtitle:
                    'When verified customers request custom quotations for your services, they will appear here.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView.separated(
                  padding: const EdgeInsets.all(16),
                  itemCount: _inquiries.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 12),
                  itemBuilder: (context, index) {
                    final inq = _inquiries[index];
                    final canQuote =
                        inq.status == 'submitted' || inq.status == 'quoted';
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
                                    '${inq.customerName} • ${inq.eventDate}',
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                                Chip(
                                  label: Text(inq.status.toUpperCase()),
                                  visualDensity: VisualDensity.compact,
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Location: ${inq.eventLocationSummary}'
                              '${inq.budgetAmount != null ? " • Budget ${formatPhp(inq.budgetAmount!)}" : ""}',
                              style: const TextStyle(
                                fontSize: 12.5,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: 8),
                            Text(inq.description),
                            if (inq.quotations.isNotEmpty) ...[
                              const SizedBox(height: 8),
                              for (final q in inq.quotations)
                                Text(
                                  'Quoted ${q.quotationReference}: ${formatPhp(q.totalAmount)} (${q.status.toUpperCase()})',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w600,
                                    color: AppColors.primary,
                                  ),
                                ),
                            ],
                            if (canQuote) ...[
                              const SizedBox(height: 10),
                              Align(
                                alignment: Alignment.centerRight,
                                child: ElevatedButton.icon(
                                  style: ElevatedButton.styleFrom(
                                    minimumSize: const Size(0, 40),
                                  ),
                                  onPressed: () =>
                                      _openSendQuotationDialog(inq),
                                  icon: const Icon(
                                    Icons.request_quote_outlined,
                                    size: 18,
                                  ),
                                  label: const Text('Send Quotation'),
                                ),
                              ),
                            ],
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
