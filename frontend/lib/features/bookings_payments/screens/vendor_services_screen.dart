import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../services/milestone3_api_service.dart';

/// Approved Vendor catalog management screen: list services, create new service,
/// toggle active/paused status, and manage service date availability.
class VendorServicesScreen extends StatefulWidget {
  const VendorServicesScreen({super.key, this.apiService});

  final Milestone3ApiService? apiService;

  @override
  State<VendorServicesScreen> createState() => _VendorServicesScreenState();
}

class _VendorServicesScreenState extends State<VendorServicesScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<MarketplaceService> _services = const [];
  List<MarketplaceCategory> _categories = const [];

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
      final results = await Future.wait([
        _api.listVendorServices(),
        _api.fetchCategories(),
      ]);
      if (!mounted) return;
      setState(() {
        _services = results[0] as List<MarketplaceService>;
        _categories = results[1] as List<MarketplaceCategory>;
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

  Future<void> _openCreateServiceDialog() async {
    if (_categories.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('No marketplace categories available.')),
      );
      return;
    }

    final formKey = GlobalKey<FormState>();
    var selectedCategoryId = _categories.first.id;
    var pricingMethod = 'fixed';
    final nameCtrl = TextEditingController();
    final specialtyCtrl = TextEditingController();
    final priceCtrl = TextEditingController(text: '25000');
    final coverageCtrl = TextEditingController(text: 'Metro Manila');
    final descCtrl = TextEditingController();
    var saving = false;
    String? dialogError;

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setLocalState) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Publish Vendor Service'),
          content: SingleChildScrollView(
            child: Form(
              key: formKey,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  DropdownButtonFormField<String>(
                    initialValue: selectedCategoryId,
                    decoration: const InputDecoration(labelText: 'Category'),
                    items: _categories
                        .map(
                          (cat) => DropdownMenuItem(
                            value: cat.id,
                            child: Text(cat.name),
                          ),
                        )
                        .toList(),
                    onChanged: (val) {
                      if (val != null) {
                        setLocalState(() => selectedCategoryId = val);
                      }
                    },
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: nameCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Service Title',
                    ),
                    validator: (val) => (val == null || val.trim().length < 2)
                        ? 'Enter service title'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: specialtyCtrl,
                    decoration: const InputDecoration(labelText: 'Specialty'),
                    validator: (val) => (val == null || val.trim().length < 2)
                        ? 'Enter specialty'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    initialValue: pricingMethod,
                    decoration: const InputDecoration(
                      labelText: 'Pricing Method',
                    ),
                    items: const [
                      DropdownMenuItem(value: 'fixed', child: Text('Fixed')),
                      DropdownMenuItem(
                        value: 'per_event',
                        child: Text('Per Event'),
                      ),
                      DropdownMenuItem(
                        value: 'per_person',
                        child: Text('Per Person'),
                      ),
                      DropdownMenuItem(value: 'hourly', child: Text('Hourly')),
                      DropdownMenuItem(
                        value: 'custom_quotation',
                        child: Text('Custom Quotation Only'),
                      ),
                    ],
                    onChanged: (val) {
                      if (val != null) {
                        setLocalState(() => pricingMethod = val);
                      }
                    },
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: priceCtrl,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      labelText: 'Starting Price (PHP)',
                    ),
                    validator: (val) {
                      final p = double.tryParse((val ?? '').trim());
                      if (p == null || p <= 0) return 'Enter positive price';
                      return null;
                    },
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: coverageCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Service Coverage',
                    ),
                    validator: (val) => (val == null || val.trim().length < 2)
                        ? 'Enter coverage'
                        : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: descCtrl,
                    maxLines: 3,
                    decoration: const InputDecoration(labelText: 'Description'),
                    validator: (val) => (val == null || val.trim().length < 10)
                        ? 'At least 10 characters required'
                        : null,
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
                        await _api.createVendorService(
                          categoryId: selectedCategoryId,
                          name: nameCtrl.text.trim(),
                          description: descCtrl.text.trim(),
                          specialty: specialtyCtrl.text.trim(),
                          startingPrice: double.parse(priceCtrl.text.trim()),
                          pricingMethod: pricingMethod,
                          serviceCoverage: coverageCtrl.text.trim(),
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
              child: const Text('Create Service'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _openAvailabilityDialog(MarketplaceService service) async {
    var pickedDate = DateTime.now().add(const Duration(days: 14));
    var isAvailable = false;
    final notesCtrl = TextEditingController();
    var saving = false;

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
          title: Text('Availability — ${service.name}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text('Selected Date: ${iso(pickedDate)}'),
                trailing: TextButton(
                  onPressed: () async {
                    final now = DateTime.now();
                    final chosen = await showDatePicker(
                      context: dialogContext,
                      initialDate: pickedDate,
                      firstDate: DateTime(now.year, now.month, now.day),
                      lastDate: DateTime(now.year + 3),
                    );
                    if (chosen != null) {
                      setLocalState(() => pickedDate = chosen);
                    }
                  },
                  child: const Text('Change'),
                ),
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(
                  isAvailable ? 'Date Available' : 'Block / Mark Unavailable',
                ),
                value: isAvailable,
                onChanged: (val) => setLocalState(() => isAvailable = val),
              ),
              TextField(
                controller: notesCtrl,
                decoration: const InputDecoration(
                  labelText: 'Calendar Note (Optional)',
                ),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: saving ? null : () => Navigator.of(dialogContext).pop(),
              child: const Text('Close'),
            ),
            ElevatedButton(
              onPressed: saving
                  ? null
                  : () async {
                      setLocalState(() => saving = true);
                      try {
                        await _api.upsertServiceAvailability(
                          serviceId: service.id,
                          availableDate: iso(pickedDate),
                          isAvailable: isAvailable,
                          notes: notesCtrl.text.trim(),
                        );
                        if (dialogContext.mounted) {
                          Navigator.of(dialogContext).pop();
                        }
                        await _load();
                      } catch (err) {
                        if (mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(content: Text(err.toString())),
                          );
                        }
                        setLocalState(() => saving = false);
                      }
                    },
              child: const Text('Save Slot'),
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
        title: const Text('Manage Vendor Services'),
        actions: [
          IconButton(
            icon: const Icon(Icons.add_circle_outline),
            tooltip: 'Add Service',
            onPressed: _openCreateServiceDialog,
          ),
          const AppDrawerMenuButton(),
        ],
      ),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: 'vendor_services',
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openCreateServiceDialog,
        icon: const Icon(Icons.add),
        label: const Text('New Service'),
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
            : _services.isEmpty
            ? const AppEmptyState(
                icon: Icons.storefront_outlined,
                title: 'No Published Services',
                subtitle:
                    'Add your first event service offering so verified customers can discover and book you.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 90),
                  itemCount: _services.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 12),
                  itemBuilder: (context, index) {
                    final srv = _services[index];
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
                                    srv.name,
                                    style: const TextStyle(
                                      fontSize: 15.5,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                                Chip(
                                  label: Text(
                                    srv.pricingMethod.label.toUpperCase(),
                                  ),
                                  visualDensity: VisualDensity.compact,
                                ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '${srv.categoryName} • ${srv.serviceCoverage}',
                              style: const TextStyle(
                                fontSize: 12.5,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Base Rate: ${formatPhp(srv.startingPricePhp)} / ${srv.displayUnit}',
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                color: AppColors.primary,
                              ),
                            ),
                            const SizedBox(height: 10),
                            Wrap(
                              spacing: 8,
                              children: [
                                OutlinedButton.icon(
                                  onPressed: () =>
                                      _openAvailabilityDialog(srv),
                                  icon: const Icon(
                                    Icons.calendar_month_outlined,
                                    size: 16,
                                  ),
                                  label: const Text('Availability'),
                                ),
                                TextButton(
                                  onPressed: () async {
                                    await _api.updateVendorServiceStatus(
                                      serviceId: srv.id,
                                      status: 'paused',
                                    );
                                    await _load();
                                  },
                                  child: const Text('Pause Listing'),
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
