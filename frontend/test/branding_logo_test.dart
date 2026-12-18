import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/admin/widgets/admin_app_bar.dart';
import 'package:frontend/features/dashboard/widgets/dashboard_app_bar.dart';
import 'package:frontend/shared/widgets/handaan_logo.dart';

void main() {
  testWidgets('DashboardAppBar renders official HandaanLogo asset', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          appBar: DashboardAppBar(isAuthenticated: false),
        ),
      ),
    );

    expect(find.byType(HandaanLogo), findsOneWidget);
    final image = tester.widget<Image>(find.byType(Image));
    expect(image.fit, BoxFit.contain);
    expect((image.image as AssetImage).assetName, HandaanLogo.assetPath);
  });

  testWidgets('AdminAppBar renders official HandaanLogo asset', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          appBar: AdminAppBar(title: 'Admin Console'),
        ),
      ),
    );

    expect(find.byType(HandaanLogo), findsOneWidget);
    final image = tester.widget<Image>(find.byType(Image));
    expect(image.fit, BoxFit.contain);
    expect((image.image as AssetImage).assetName, HandaanLogo.assetPath);
  });

  testWidgets('HandaanLogo applies soft ivory container on dark surfaces', (
    tester,
  ) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: HandaanLogo(size: 40, onDarkSurface: true),
        ),
      ),
    );

    final container = tester.widget<Container>(find.byType(Container));
    final decoration = container.decoration! as BoxDecoration;
    expect(decoration.color, const Color(0xFFF8F5ED));
  });
}
