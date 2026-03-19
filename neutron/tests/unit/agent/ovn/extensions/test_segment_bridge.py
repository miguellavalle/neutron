# Copyright (c) 2026 Red Hat, Inc.
# All Rights Reserved.
#
#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.
#
# Licensed under the Apache License, Version 2.0

from neutron.agent.ovn.extensions import segment_bridge
from neutron.tests import base


class TestSegmentBridgeParsing(base.BaseTestCase):

    def test_parse_ovn_bridge_mappings(self):
        value = "physnet1:br-ex-100, physnet2:br-provider-200"
        self.assertEqual(
            [('physnet1', 'br-ex-100'),
             ('physnet2', 'br-provider-200')],
            segment_bridge.parse_ovn_bridge_mappings(value))

    def test_parse_ovn_bridge_mappings_ignores_invalid_items(self):
        value = "physnet1:br-ex-100,broken,no_colon, :br-x , physnet2: "
        self.assertEqual(
            [('physnet1', 'br-ex-100')],
            segment_bridge.parse_ovn_bridge_mappings(value))

    def test_ordered_prefixes_longest_first(self):
        prefixes = ['br-', 'br-ex-', '']
        self.assertEqual(['br-ex-', 'br-'],
                         segment_bridge.ordered_prefixes(prefixes))

    def test_matching_prefix_longest_wins(self):
        prefixes = ['br-', 'br-ex-']
        self.assertEqual('br-ex-',
                         segment_bridge.matching_prefix('br-ex-100',
                                                        prefixes))

    def test_trunk_bridge_from_prefix(self):
        self.assertEqual('br-ex',
                         segment_bridge.trunk_bridge_from_prefix('br-ex-'))
        self.assertIsNone(
            segment_bridge.trunk_bridge_from_prefix('br-ex'))

    def test_vlan_from_bridge_name_valid(self):
        self.assertEqual(100,
                         segment_bridge.vlan_from_bridge_name('br-ex-100',
                                                              'br-ex-'))

    def test_vlan_from_bridge_name_invalid(self):
        self.assertIsNone(
            segment_bridge.vlan_from_bridge_name('br-ex-foo', 'br-ex-'))
        self.assertIsNone(
            segment_bridge.vlan_from_bridge_name('br-ex-0', 'br-ex-'))
        self.assertIsNone(
            segment_bridge.vlan_from_bridge_name('br-ex-4095', 'br-ex-'))

    def test_desired_segment_bridges_from_mappings(self):
        value = ",".join([
            "physnet1:br-ex-100",
            "physnet2:br-provider-200",
            "physnet3:br-storage",
            "physnet4:br-ex-foo",
        ])
        prefixes = ['br-ex-', 'br-provider-']

        desired = segment_bridge.desired_segment_bridges_from_mappings(
            value, prefixes)

        expected = {
            segment_bridge.SegmentBridge(
                physnet='physnet1',
                bridge='br-ex-100',
                trunk_bridge='br-ex',
                vlan=100),
            segment_bridge.SegmentBridge(
                physnet='physnet2',
                bridge='br-provider-200',
                trunk_bridge='br-provider',
                vlan=200),
        }
        self.assertEqual(expected, desired)


class TestOvsBridgeMappingsUpdatedEvent(base.BaseTestCase):

    def test_ovs_event_match_fn_true_on_change(self):
        event = segment_bridge.OvsBridgeMappingsUpdatedEvent(
            ovn_agent=type('A', (), {'__getitem__': lambda *_: None})())

        row = type('R', (), {
            'external_ids': {'ovn-bridge-mappings': 'p1:br-ex-100'}})()
        old = type('R', (), {
            'external_ids': {'ovn-bridge-mappings': 'p1:br-ex-200'}})()

        self.assertTrue(event.match_fn(event.ROW_UPDATE, row, old))

    def test_ovs_event_match_fn_false_when_same(self):
        event = segment_bridge.OvsBridgeMappingsUpdatedEvent(
            ovn_agent=type('A', (), {'__getitem__': lambda *_: None})())

        row = type('R', (), {
            'external_ids': {'ovn-bridge-mappings': 'p1:br-ex-100'}})()
        old = type('R', (), {
            'external_ids': {'ovn-bridge-mappings': 'p1:br-ex-100'}})()

        self.assertFalse(event.match_fn(event.ROW_UPDATE, row, old))

