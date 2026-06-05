import torch, json, sys
state = torch.load('GourmetVault/v22.0/predictions/gnn_v22_model.pt', map_location='cpu')
print('Keys:', list(state.keys()))
if 'model_state_dict' in state:
    msd = state['model_state_dict']
    print('Model keys:', list(msd.keys()))
    print('node_dim:', state.get('node_dim'))
    print('edge_dim:', state.get('edge_dim'))
    print('hidden_dim:', state.get('hidden_dim'))
