import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../services/milestone3_api_service.dart';
import 'customer_bookings_screen.dart';

/// Launches the Milestone 3 Direct Booking bottom sheet for eligible priced services.
Future<void> showDirectBookingSheet(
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
    builder: (_) => _DirectBookingSheet(
      service: service,
      api: apiService ?? Milestone3ApiService.instance,
    ),
  );
}

class _DirectBookingSheet extends StatefulWidget {
  const _DirectBookingSheet({required this.service, required this.api});

  final MarketplaceService service;
  final Milestone3ApiService api;

  @override
  State<_DirectBookingSheet> createState() => _DirectBookingSheetState();
}

class _DirectBookingSheetState extends State<_DirectBookingSheet> {
  final _formKey = GlobalKey<FormState>();
  final _eventNameCtrl = TextEditingController();
  final _cityCtrl = TextEditingController(text: 'Metro Manila');
  final _attendeesCtrl = TextEditingController(text: '80');
  final _quantityCtrl = TextEditingController(text: '1');
  final _notesCtrl = TextEditingController();

  DateTime _selectedDate = DateTime.now().add(const Duration(days: 21));
  String _eventType = 'wedding';
  String? _selectedPackageId;
  bool _submitting = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _eventNameCtrl.text = '${widget.service.name} Celebration';
    if (widget.service.city.isNotEmpty) {
      _cityCtrl.text = widget.service.city;
    }
    if (widget.service.packages.isNotEmpty) {
      _selectedPackageId = widget.service.packages.first.id;
    }
    if (widget.service.pricingMethod == MarketplacePricingMethod.perPerson) {
      _quantityCtrl.text = '${widget.service.minUnits ?? 80}';
    }
  }

  @override
  void dispose() {
    _eventNameCtrl.dispose();
    _cityCtrl.dispose();
    _attendeesCtrl.dispose();
    _quantityCtrl.dispose();
    _notesCtrl.dispose();
    super.dispose();
  }

  String _isoDate(DateTime d) {
    final m = d.month.toString().padLeft(2, '0');
    final day = d.day.toString().padLeft(2, '0');
    return '${d.year}-$m-$day';
  }

  double _estimatedTotal() {
    if (_selectedPackageId != null) {
      for (final pkg in widget.service.packages) {
        if (pkg.id == _selectedPackageId) return pkg.pricePhp;
      }
    }
    final qty = int.tryParse(_quantityCtrl.text.trim()) ?? 1;
    if (widget.service.pricingMethod == MarketplacePricingMethod.perPerson ||
        widget.service.pricingMethod == MarketplacePricingMethod.hourly) {
      return widget.service.startingPricePhp * (qty < 1 ? 1 : qty);
    }
    return widget.service.startingPricePhp;
  }

  Future<void> _pickDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDate,
      firstDate: DateTime(now.year, now.month, now.day),
      lastDate: DateTime(now.year + 3),
    );
    if (picked != null) {
      setState(() => _selectedDate = picked);
    }
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final qty = int.tryParse(_quantityCtrl.text.trim()) ?? 1;
      final attendees = int.tryParse(_attendeesCtrl.text.trim()) ?? 50;
      final booking = await widget.api.createDirectBooking(
        serviceId: widget.service.id,
        servicePackageId: _selectedPackageId,
        serviceDate: _isoDate(_selectedDate),
        quantity: qty < 1 ? 1 : qty,
        eventName: _eventNameCtrl.text.trim(),
        eventType: _eventType,
        expectedAttendees: attendees < 1 ? 50 : attendees,
        city: _cityCtrl.text.trim(),
        requirementNotes: _notesCtrl.text.trim(),
      );
      if (!mounted) return;
      final navigator = Navigator.of(context);
      navigator.pop();
      navigator.push(
        MaterialPageRoute(
          builder: (_) =>
              CustomerBookingsScreen(highlightBookingId: booking.id),
        ),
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
    final needsQuantity =
        _selectedPackageId == null &&
        (widget.service.pricingMethod == MarketplacePricingMethod.perPerson ||
            widget.service.pricingMethod == MarketplacePricingMethod.hourly);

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
                  'Direct Booking — ${widget.service.name}',
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Direct booking locks your service date once verified Xendit payment settles.',
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: AppColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 14),
                if (widget.service.packages.isNotEmpty) ...[
                  DropdownButtonFormField<String?>(
                    initialValue: _selectedPackageId,
                    isExpanded: true,
                    decoration: const InputDecoration(
                      labelText: 'Service Package',
                    ),
                    items: [
                      const DropdownMenuItem<String?>(
                        value: null,
                        child: Text('Base Rate (No Package)'),
                      ),
                      ...widget.service.packages.map(
                        (pkg) => DropdownMenuItem<String?>(
                          value: pkg.id,
                          child: Text(
                            '${pkg.packageName} (${formatPhp(pkg.pricePhp)})',
                          ),
                        ),
                      ),
                    ],
                    onChanged: (val) =>
                        setState(() => _selectedPackageId = val),
                  ),
                  const SizedBox(height: 12),
                ],
                if (needsQuantity) ...[
                  TextFormField(
                    controller: _quantityCtrl,
                    keyboardType: TextInputType.number,
                    decoration: InputDecoration(
                      labelText:
                          widget.service.pricingMethod ==
                              MarketplacePricingMethod.perPerson
                          ? 'Guest Count (pax)'
                          : 'Hours Required',
                    ),
                    onChanged: (_) => setState(() {}),
                    validator: (val) {
                      final n = int.tryParse((val ?? '').trim());
                      if (n == null || n < 1) return 'Enter a valid quantity.';
                      return null;
                    },
                  ),
                  const SizedBox(height: 12),
                ],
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
                            labelText: 'Service Date',
                            suffixIcon: Icon(
                              Icons.calendar_today_outlined,
                              size: 18,
                            ),
                          ),
                          child: Text(_isoDate(_selectedDate)),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _eventNameCtrl,
                  decoration: const InputDecoration(labelText: 'Event Name'),
                  validator: (val) => (val == null || val.trim().length < 2)
                      ? 'Enter your event name.'
                      : null,
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      flex: 2,
                      child: TextFormField(
                        controller: _cityCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Event City',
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
                        controller: _attendeesCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Attendees',
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _notesCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(
                    labelText: 'Special Notes / Requirements (Optional)',
                  ),
                ),
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.primaryLight,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Authoritative Booking Total',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      Text(
                        formatPhp(_estimatedTotal()),
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: AppColors.primary,
                        ),
                      ),
                    ],
                  ),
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
                        : const Text('Confirm Direct Booking & Proceed to Pay'),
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
