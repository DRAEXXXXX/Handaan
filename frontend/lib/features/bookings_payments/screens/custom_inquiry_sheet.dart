import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../services/milestone3_api_service.dart';
import 'customer_inquiries_screen.dart';

/// Launches the Milestone 3 Custom Inquiry bottom sheet for personalized vendor quotes.
Future<void> showCustomInquirySheet(
  BuildContext context, {
  required MarketplaceService service,
  Milestone3ApiService? apiService,
}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (_) => _CustomInquirySheet(
      service: service,
      api: apiService ?? Milestone3ApiService.instance,
    ),
  );
}

class _CustomInquirySheet extends StatefulWidget {
  const _CustomInquirySheet({required this.service, required this.api});

  final MarketplaceService service;
  final Milestone3ApiService api;

  @override
  State<_CustomInquirySheet> createState() => _CustomInquirySheetState();
}

class _CustomInquirySheetState extends State<_CustomInquirySheet> {
  final _formKey = GlobalKey<FormState>();
  final _eventNameCtrl = TextEditingController();
  final _locationCtrl = TextEditingController();
  final _budgetCtrl = TextEditingController();
  final _descriptionCtrl = TextEditingController();

  DateTime _eventDate = DateTime.now().add(const Duration(days: 30));
  String _eventType = 'wedding';
  bool _submitting = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _eventNameCtrl.text = '${widget.service.name} Event Inquiry';
    _locationCtrl.text = widget.service.city.isNotEmpty
        ? widget.service.city
        : 'Metro Manila';
  }

  @override
  void dispose() {
    _eventNameCtrl.dispose();
    _locationCtrl.dispose();
    _budgetCtrl.dispose();
    _descriptionCtrl.dispose();
    super.dispose();
  }

  String _isoDate(DateTime d) {
    final m = d.month.toString().padLeft(2, '0');
    final day = d.day.toString().padLeft(2, '0');
    return '${d.year}-$m-$day';
  }

  Future<void> _pickDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _eventDate,
      firstDate: DateTime(now.year, now.month, now.day),
      lastDate: DateTime(now.year + 3),
    );
    if (picked != null) {
      setState(() => _eventDate = picked);
    }
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final parsedBudget = double.tryParse(_budgetCtrl.text.trim());
      await widget.api.createCustomInquiry(
        eventType: _eventType,
        eventDate: _isoDate(_eventDate),
        eventLocationSummary: _locationCtrl.text.trim(),
        requestedCategories: [widget.service.categoryName],
        serviceId: widget.service.id,
        serviceCategoryName: widget.service.categoryName,
        budgetAmount: parsedBudget,
        description: _descriptionCtrl.text.trim(),
        eventName: _eventNameCtrl.text.trim(),
      );
      if (!mounted) return;
      final navigator = Navigator.of(context);
      navigator.pop();
      navigator.push(
        MaterialPageRoute(builder: (_) => const CustomerInquiriesScreen()),
      );
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _submitting = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(20, 16, 20, 20 + bottomInset),
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Custom Inquiry — ${widget.service.name}',
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                const Text(
                  'Describe your event needs so the vendor can respond with an itemized quotation.',
                  style: TextStyle(
                    fontSize: 12.5,
                    color: AppColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _eventType,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Event Type',
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'wedding',
                            child: Text('Wedding'),
                          ),
                          DropdownMenuItem(
                            value: 'birthday',
                            child: Text('Birthday'),
                          ),
                          DropdownMenuItem(
                            value: 'debut',
                            child: Text('Debut'),
                          ),
                          DropdownMenuItem(
                            value: 'corporate_event',
                            child: Text('Corporate Event'),
                          ),
                          DropdownMenuItem(
                            value: 'reunion',
                            child: Text('Reunion'),
                          ),
                          DropdownMenuItem(
                            value: 'other',
                            child: Text('Other'),
                          ),
                        ],
                        onChanged: (val) {
                          if (val != null) setState(() => _eventType = val);
                        },
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: InkWell(
                        onTap: _pickDate,
                        child: InputDecorator(
                          decoration: const InputDecoration(
                            labelText: 'Event Date',
                            suffixIcon: Icon(
                              Icons.calendar_today_outlined,
                              size: 18,
                            ),
                          ),
                          child: Text(_isoDate(_eventDate)),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _eventNameCtrl,
                  decoration: const InputDecoration(labelText: 'Event Title'),
                  validator: (val) => (val == null || val.trim().length < 2)
                      ? 'Enter event title'
                      : null,
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _locationCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Location / City',
                        ),
                        validator: (val) =>
                            (val == null || val.trim().length < 2)
                            ? 'Required'
                            : null,
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextFormField(
                        controller: _budgetCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Target Budget (PHP)',
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _descriptionCtrl,
                  maxLines: 3,
                  decoration: const InputDecoration(
                    labelText: 'Detailed Event & Service Requirements',
                    hintText:
                        'Guest count, setup timeline, special requests...',
                  ),
                  validator: (val) => (val == null || val.trim().length < 5)
                      ? 'Provide at least 5 characters.'
                      : null,
                ),
                if (_error != null) ...[
                  const SizedBox(height: 10),
                  Text(
                    _error!,
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: AppColors.error,
                    ),
                  ),
                ],
                const SizedBox(height: 14),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton(
                    onPressed: _submitting ? null : _submit,
                    child: _submitting
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Colors.white,
                            ),
                          )
                        : const Text('Submit Custom Inquiry'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
